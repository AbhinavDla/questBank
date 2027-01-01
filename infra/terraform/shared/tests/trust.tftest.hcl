# Who may become what. A mistake here is the most expensive one in this folder.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{}" }
  }
}

variables {
  alarm_email = "me@example.com"
}

run "each_role_trusts_one_kind_of_job" {
  command = plan

  assert {
    condition = alltrue([
      for name, document in data.aws_iam_policy_document.github :
      one([
        for rule in document.statement[0].condition : rule.values
        if endswith(rule.variable, ":sub")
        ]) == tolist([
        name == "pull_request"
        ? "repo:AbhinavDla/questbank:pull_request"
        : "repo:AbhinavDla/questbank:environment:${name}"
      ])
    ])
    error_message = "Staging's role must not be usable for production, nor by another repository."
  }
  assert {
    condition     = aws_ecr_repository.api.image_tag_mutability == "IMMUTABLE"
    error_message = "A tag is a commit."
  }
}
