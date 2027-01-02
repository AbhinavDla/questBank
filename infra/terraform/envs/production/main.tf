terraform {
  required_version = ">= 1.11"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # Its own state, so a mistake in one environment can't touch the other
  backend "s3" {
    key          = "production/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = { project = "questbank", env = "production" }
  }
}

variable "image" {
  type = string
}

variable "web_origin" {
  type = string
}

variable "alarm_email" {
  type = string
}

# Claude, mail, Google and reminders. All optional, and off until you set them (docs/setup.md)
variable "ai_enabled" {
  type    = bool
  default = false
}

variable "mail_from" {
  type    = string
  default = ""
}

variable "google_client_id" {
  type    = string
  default = ""
}

variable "more_secrets" {
  type    = set(string)
  default = []
}

module "questbank" {
  source      = "../../modules/service"
  env         = "production"
  image       = var.image
  web_origin  = var.web_origin
  alarm_email = var.alarm_email

  ai_enabled       = var.ai_enabled
  mail_from        = var.mail_from
  google_client_id = var.google_client_id
  more_secrets     = var.more_secrets

  min_tasks = 2 # one may die without anybody noticing
  max_tasks = 4
}

output "github_variables" {
  value = module.questbank.github_variables
}

output "api_addresses" {
  value = module.questbank.api_addresses
}
