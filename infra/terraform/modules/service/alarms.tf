# The alarms of docs/runbook.md. Our logs are JSON, so CloudWatch can count in them.
resource "aws_sns_topic" "alarms" {
  name = "${local.name}-alarms"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alarms.arn
  protocol  = "email" # AWS sends a mail first, and you have to say yes in it
  endpoint  = var.alarm_email
}

locals {
  numbers = {
    requests           = { log = "api", pattern = "{ $.status = * }", value = "1" }
    failures           = { log = "api", pattern = "{ $.status >= 500 }", value = "1" }
    request_ms         = { log = "api", pattern = "{ $.ms = * }", value = "$.ms" }
    jobs_dead          = { log = "worker", pattern = "{ $.jobs_dead = * }", value = "$.jobs_dead" }
    oldest_job_seconds = { log = "worker", pattern = "{ $.oldest_job_seconds = * }", value = "$.oldest_job_seconds" }
  }
  namespace = "QuestBank/${var.env}"
}

resource "aws_cloudwatch_log_metric_filter" "numbers" {
  for_each       = local.numbers
  name           = each.key
  log_group_name = aws_cloudwatch_log_group.logs[each.value.log].name
  pattern        = each.value.pattern

  metric_transformation {
    name      = each.key
    namespace = local.namespace
    value     = each.value.value
  }
}

resource "aws_cloudwatch_metric_alarm" "failures" {
  alarm_name          = "${local.name}: more than 1% of requests fail"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 1
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching" # nobody is using it: fine
  alarm_actions       = [aws_sns_topic.alarms.arn]

  metric_query {
    id          = "percent"
    expression  = "100 * FILL(failures, 0) / requests"
    return_data = true
  }

  dynamic "metric_query" {
    for_each = toset(["failures", "requests"])
    content {
      id = metric_query.value
      metric {
        metric_name = metric_query.value
        namespace   = local.namespace
        period      = 300
        stat        = "Sum"
      }
    }
  }
}

resource "aws_cloudwatch_metric_alarm" "slow" {
  alarm_name          = "${local.name}: 5% of requests take over 300 ms"
  metric_name         = "request_ms"
  namespace           = local.namespace
  extended_statistic  = "p95"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 300
  period              = 300
  evaluation_periods  = 2
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarms.arn]
}

resource "aws_cloudwatch_metric_alarm" "jobs" {
  for_each            = { jobs_dead = 0, oldest_job_seconds = 600 }
  alarm_name          = "${local.name}: ${each.key} above ${each.value}"
  metric_name         = each.key
  namespace           = local.namespace
  statistic           = "Maximum"
  comparison_operator = "GreaterThanThreshold"
  threshold           = each.value
  period              = 300
  evaluation_periods  = 1
  treat_missing_data  = "breaching" # a silent worker is a dead worker
  alarm_actions       = [aws_sns_topic.alarms.arn]
}
