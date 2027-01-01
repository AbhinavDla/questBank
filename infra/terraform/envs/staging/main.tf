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
    key          = "staging/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = "us-east-1"
  default_tags {
    tags = { project = "questbank", env = "staging" }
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

module "questbank" {
  source      = "../../modules/service"
  env         = "staging"
  image       = var.image
  web_origin  = var.web_origin
  alarm_email = var.alarm_email

  may_be_destroyed = true # staging is for trying things, and for saving money
}

output "github_variables" {
  value = module.questbank.github_variables
}

output "api_addresses" {
  value = module.questbank.api_addresses
}
