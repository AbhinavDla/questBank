# Plans the module against a pretend AWS: no account, no cost. Run "terraform test".
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_region" {
    defaults = { region = "us-east-1" }
  }
  mock_data "aws_subnets" {
    defaults = { ids = ["subnet-1", "subnet-2"] }
  }
}

variables {
  env         = "staging"
  image       = "example/questbank-api:abc"
  web_origin  = "https://staging.example.com"
  alarm_email = "me@example.com"
}

run "photos_are_private_and_places_stay" {
  command = plan

  assert {
    condition     = aws_s3_bucket_public_access_block.photos.restrict_public_buckets
    error_message = "The photo bucket must never be public."
  }
  assert {
    condition     = aws_s3_bucket_lifecycle_configuration.photos.rule[0].filter[0].prefix == "checks/"
    error_message = "Only photo checks expire. Photos of a place are needed as long as the quest lives."
  }
  assert {
    condition     = aws_s3_bucket.photos.force_destroy == false
    error_message = "Deleting a bucket with photos in it must be asked for."
  }
}

run "secrets_are_names_not_values" {
  command = plan

  assert {
    condition = alltrue([
      for secret in aws_ecs_express_gateway_service.api.primary_container[0].secret :
      startswith(secret.value_from, "arn:aws:ssm:us-east-1:123456789012:parameter/questbank/staging/")
    ])
    error_message = "A container gets the address of a secret, in its own environment."
  }
}

run "a_silent_worker_rings" {
  command = plan

  assert {
    condition = alltrue([
      for alarm in aws_cloudwatch_metric_alarm.jobs : alarm.treat_missing_data == "breaching"
    ])
    error_message = "If the worker says nothing, that is the alarm."
  }
}

run "no_third_environment" {
  command = plan
  variables {
    env = "test"
  }
  expect_failures = [var.env]
}

run "no_mail_address_no_permission_to_send" {
  command = plan

  assert {
    condition     = length(aws_iam_role_policy.mail) == 0
    error_message = "Without an address, the app may not send mail."
  }
}

run "mail_only_from_our_address" {
  command = plan
  variables {
    mail_from    = "QuestBank <hello@example.com>"
    more_secrets = ["TOKEN_KEY"]
  }

  assert {
    condition     = jsondecode(aws_iam_role_policy.mail[0].policy).Statement[0].Condition.StringEquals["ses:FromAddress"] == "hello@example.com"
    error_message = "Only our own address, without the name in front."
  }
  assert {
    condition     = contains(local.worker_secrets, "TOKEN_KEY")
    error_message = "The worker hands back Google's permission, so it needs the key too."
  }
}

run "no_unknown_secrets" {
  command = plan
  variables {
    more_secrets = ["AWS_SECRET_ACCESS_KEY"]
  }
  expect_failures = [var.more_secrets]
}
