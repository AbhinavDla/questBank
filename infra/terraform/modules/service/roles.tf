# Three roles for three jobs. None of them can do more than its own.
locals {
  roles = {
    execution = { # ECS itself: fetch the image and the secrets, write logs
      trusts = "ecs-tasks.amazonaws.com"
      policy = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
    }
    infrastructure = { # Express Mode: load balancer, scaling, security groups
      trusts = "ecs.amazonaws.com"
      policy = "arn:aws:iam::aws:policy/service-role/AmazonECSInfrastructureRoleforExpressGatewayServices"
    }
    task = { # our own code
      trusts = "ecs-tasks.amazonaws.com"
      policy = null
    }
  }
}

resource "aws_iam_role" "ecs" {
  for_each = local.roles
  name     = "${local.name}-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = each.value.trusts }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ecs" {
  for_each   = { for name, role in local.roles : name => role if role.policy != null }
  role       = aws_iam_role.ecs[each.key].name
  policy_arn = each.value.policy
}

resource "aws_iam_role_policy" "secrets" {
  name = "read-our-secrets"
  role = aws_iam_role.ecs["execution"].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "ssm:GetParameters"
      Resource = [for name in local.worker_secrets : "${local.parameters}/${name}"]
    }]
  })
}

resource "aws_iam_role_policy" "photos" {
  name = "photos-and-nothing-else"
  role = aws_iam_role.ecs["task"].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
      Resource = "${aws_s3_bucket.photos.arn}/*"
    }]
  })
}

# Only when there is an address to send from, and only from that one
resource "aws_iam_role_policy" "mail" {
  count = var.mail_from == "" ? 0 : 1
  name  = "send-our-mail"
  role  = aws_iam_role.ecs["task"].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "ses:SendEmail"
      Resource  = "*"
      Condition = { StringEquals = { "ses:FromAddress" = regex("[^<> ]+@[^<> ]+", var.mail_from) } }
    }]
  })
}
