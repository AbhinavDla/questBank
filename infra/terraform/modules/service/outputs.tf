# What GitHub's environment settings and the web app need to know
output "github_variables" {
  value = {
    ECS_EXECUTION_ROLE      = aws_iam_role.ecs["execution"].arn
    ECS_INFRASTRUCTURE_ROLE = aws_iam_role.ecs["infrastructure"].arn
    ECS_TASK_ROLE           = aws_iam_role.ecs["task"].arn
    PHOTO_BUCKET            = aws_s3_bucket.photos.bucket
    WEB_ORIGIN              = var.web_origin
    AI_ENABLED              = tostring(var.ai_enabled)
    MAIL_FROM               = var.mail_from
    GOOGLE_CLIENT_ID        = var.google_client_id
    MORE_SECRETS            = join(" ", var.more_secrets)
  }
}

output "api_addresses" {
  value = [for path in aws_ecs_express_gateway_service.api.ingress_paths : path.endpoint]
}
