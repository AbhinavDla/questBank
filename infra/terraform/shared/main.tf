# What exists once per AWS account and must survive when staging is destroyed.
terraform {
  required_version = ">= 1.11"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # The bucket's name is given at "terraform init", see docs/infra.md
  backend "s3" {
    key          = "shared/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true # two applies at once would overwrite each other
  }
}

provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = { project = "questbank", env = "shared" }
  }
}

variable "github_repo" {
  type    = string
  default = "AbhinavDla/questbank"
}

variable "alarm_email" {
  type        = string
  description = "Who hears about the bill. Given on the command line, never committed"
}

data "aws_caller_identity" "me" {}

locals {
  account = data.aws_caller_identity.me.account_id
  envs    = toset(["staging", "production"])
}

# --- Images ---

resource "aws_ecr_repository" "api" {
  name                 = "questbank-api"
  image_tag_mutability = "IMMUTABLE" # a tag is a commit, so it can't change its mind

  image_scanning_configuration {
    scan_on_push = true
  }

  lifecycle {
    prevent_destroy = true # without images there is nothing to roll back to
  }
}

resource "aws_ecr_lifecycle_policy" "api" {
  repository = aws_ecr_repository.api.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 30 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 30 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_ecs_cluster" "default" {
  name = "default"
}

# --- GitHub may log in, without any stored key ---

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "github" {
  # "pull_request" is for reading a plan, the other two are for deploys
  for_each = setunion(local.envs, ["pull_request"])

  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values = [
        each.key == "pull_request"
        ? "repo:${var.github_repo}:pull_request"
        : "repo:${var.github_repo}:environment:${each.key}"
      ]
    }
  }
}

resource "aws_iam_role" "deploy" {
  for_each           = local.envs
  name               = "questbank-deploy-${each.key}"
  assume_role_policy = data.aws_iam_policy_document.github[each.key].json
}

resource "aws_iam_role_policy" "deploy" {
  for_each = local.envs
  name     = "deploy"
  role     = aws_iam_role.deploy[each.key].id
  policy   = data.aws_iam_policy_document.deploy[each.key].json
}

data "aws_iam_policy_document" "deploy" {
  for_each = local.envs

  statement {
    sid       = "LogInToTheImageStore"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"] # this one can't be limited
  }
  statement {
    sid = "PushAndPullOneRepository"
    actions = [
      "ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:CompleteLayerUpload",
      "ecr:GetDownloadUrlForLayer", "ecr:InitiateLayerUpload", "ecr:PutImage",
      "ecr:UploadLayerPart",
    ]
    resources = [aws_ecr_repository.api.arn]
  }
  statement {
    sid       = "TheAddressForMigrations"
    actions   = ["ssm:GetParameter"]
    resources = ["arn:aws:ssm:us-east-1:${local.account}:parameter/questbank/${each.key}/DIRECT_DATABASE_URL"]
  }
  statement {
    sid = "RollOut"
    actions = [
      "ecs:CreateExpressGatewayService", "ecs:UpdateExpressGatewayService", "ecs:UpdateService",
      "ecs:DescribeExpressGatewayService", "ecs:DescribeServices",
      "ecs:ListServiceDeployments", "ecs:DescribeServiceDeployments",
    ]
    resources = [
      "arn:aws:ecs:us-east-1:${local.account}:service/default/questbank-*-${each.key}",
      "arn:aws:ecs:us-east-1:${local.account}:service-deployment/default/questbank-*-${each.key}/*",
    ]
  }
  statement {
    sid = "NotLimitedByAws"
    actions = [
      "ecs:DescribeClusters", "ecs:DescribeTaskDefinition", "ecs:RegisterTaskDefinition",
    ]
    resources = ["*"]
  }
  statement {
    sid       = "HandOverOurOwnRoles"
    actions   = ["iam:PassRole"]
    resources = ["arn:aws:iam::${local.account}:role/questbank-${each.key}-*"]
  }
}

# Shows a plan on a pull request. Nobody has reviewed that code yet, so it only reads.
resource "aws_iam_role" "plan" {
  name               = "questbank-plan"
  assume_role_policy = data.aws_iam_policy_document.github["pull_request"].json
}

resource "aws_iam_role_policy_attachment" "plan" {
  role       = aws_iam_role.plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

# "Read only" would include our passwords and people's photos. A Deny always wins.
data "aws_iam_policy_document" "not_these" {
  statement {
    effect    = "Deny"
    actions   = ["ssm:GetParameter*"]
    resources = ["*"]
  }
  statement {
    effect    = "Deny"
    actions   = ["s3:GetObject*"]
    resources = ["arn:aws:s3:::questbank-photos-*/*"]
  }
  statement {
    effect    = "Deny"
    actions   = ["logs:GetLogEvents", "logs:FilterLogEvents", "logs:StartQuery"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "not_these" {
  name   = "not-these"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.not_these.json
}

# --- The bill ---

resource "aws_budgets_budget" "month" {
  name         = "questbank"
  budget_type  = "COST"
  limit_amount = "10"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  dynamic "notification" {
    for_each = [50, 100] # percent
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = [var.alarm_email]
    }
  }
}

# --- What to type into GitHub's settings ---

output "ecr_repository_url" {
  value = aws_ecr_repository.api.repository_url
}

output "deploy_roles" {
  value = { for env, role in aws_iam_role.deploy : env => role.arn }
}

output "plan_role" {
  value = aws_iam_role.plan.arn
}
