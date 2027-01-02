# One environment: the API, the worker, and everything they need.
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

data "aws_caller_identity" "me" {}

data "aws_region" "here" {}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

locals {
  name       = "questbank-${var.env}"
  parameters = "arn:aws:ssm:${data.aws_region.here.region}:${data.aws_caller_identity.me.account_id}:parameter/questbank/${var.env}"

  # Only names. The values are typed in by hand, so they never get into the code or the state.
  api_secrets    = concat(["DATABASE_URL", "ANTHROPIC_API_KEY"], tolist(var.more_secrets))
  worker_secrets = concat(local.api_secrets, ["DIRECT_DATABASE_URL"])

  settings = {
    PHOTO_BUCKET = aws_s3_bucket.photos.bucket
    WEB_ORIGINS  = jsonencode([var.web_origin])
    AI_ENABLED   = tostring(var.ai_enabled) # the worker reads it too: it checks the photos
    # Empty: that feature is off
    MAIL_FROM           = var.mail_from
    GOOGLE_CLIENT_ID    = var.google_client_id
    GOOGLE_REDIRECT_URI = var.google_client_id == "" ? "" : "${var.web_origin}/api/auth/google/callback"
  }
}

resource "aws_cloudwatch_log_group" "logs" {
  for_each          = toset(["api", "worker"])
  name              = "/questbank/${var.env}/${each.key}"
  retention_in_days = 30
}

# --- The API ---

resource "aws_ecs_express_gateway_service" "api" {
  service_name            = "questbank-api-${var.env}"
  execution_role_arn      = aws_iam_role.ecs["execution"].arn
  infrastructure_role_arn = aws_iam_role.ecs["infrastructure"].arn
  task_role_arn           = aws_iam_role.ecs["task"].arn
  cpu                     = var.cpu
  memory                  = var.memory
  health_check_path       = "/health/ready"

  scaling_target = [{
    min_task_count            = var.min_tasks
    max_task_count            = var.max_tasks
    auto_scaling_metric       = "AVERAGE_CPU"
    auto_scaling_target_value = 60
  }]

  primary_container {
    image          = var.image
    container_port = 8000

    aws_logs_configuration = [{
      log_group         = aws_cloudwatch_log_group.logs["api"].name
      log_stream_prefix = "api"
    }]

    dynamic "environment" {
      for_each = local.settings
      content {
        name  = environment.key
        value = environment.value
      }
    }

    dynamic "secret" {
      for_each = toset(local.api_secrets)
      content {
        name       = secret.value
        value_from = "${local.parameters}/${secret.value}"
      }
    }
  }

  # The deploy job owns the container. Without this line, the next apply would put back
  # the first image.
  lifecycle {
    ignore_changes = [primary_container]
  }

  depends_on = [aws_iam_role_policy_attachment.ecs]
}

# --- The worker: the same image, no address ---

resource "aws_ecs_task_definition" "worker" {
  family                   = "questbank-worker-${var.env}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "256"
  memory                   = "512"
  execution_role_arn       = aws_iam_role.ecs["execution"].arn
  task_role_arn            = aws_iam_role.ecs["task"].arn

  container_definitions = jsonencode([{
    name        = "worker"
    image       = var.image
    command     = ["python", "-m", "questbank.worker"]
    essential   = true
    stopTimeout = 30 # seconds to finish the current job
    environment = [for name, value in local.settings : { name = name, value = value }]
    secrets     = [for name in local.worker_secrets : { name = name, valueFrom = "${local.parameters}/${name}" }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.logs["worker"].name
        awslogs-region        = data.aws_region.here.region
        awslogs-stream-prefix = "worker"
      }
    }
  }])
}

resource "aws_security_group" "worker" {
  name        = "${local.name}-worker"
  description = "Goes out to the database and to Claude. Nobody comes in"
  vpc_id      = data.aws_vpc.default.id
}

resource "aws_vpc_security_group_egress_rule" "worker" {
  security_group_id = aws_security_group.worker.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_ecs_service" "worker" {
  name            = "questbank-worker-${var.env}"
  cluster         = "default"
  task_definition = aws_ecs_task_definition.worker.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = data.aws_subnets.default.ids
    security_groups  = [aws_security_group.worker.id]
    assign_public_ip = true # cheaper than a NAT gateway, and no rule lets anyone in
  }

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  lifecycle {
    ignore_changes = [task_definition] # the deploy job again
  }
}
