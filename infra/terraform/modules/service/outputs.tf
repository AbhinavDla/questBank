# What GitHub's environment settings and the web app need to know
output "github_variables" {
  value = {
    ECS_EXECUTION_ROLE      = aws_iam_role.ecs["execution"].arn
    ECS_INFRASTRUCTURE_ROLE = aws_iam_role.ecs["infrastructure"].arn
    ECS_TASK_ROLE           = aws_iam_role.ecs["task"].arn
    PHOTO_BUCKET            = aws_s3_bucket.photos.bucket
    WEB_ORIGIN              = var.web_origin
  }
}

output "api_addresses" {
  value = [for path in aws_ecs_express_gateway_service.api.ingress_paths : path.endpoint]
}
