# The inputs, like a function's parameters
variable "env" {
  type = string
  validation {
    condition     = contains(["staging", "production"], var.env)
    error_message = "env must be staging or production."
  }
}

variable "image" {
  type        = string
  description = "Only for the very first start. Later, the deploy job decides"
}

variable "web_origin" {
  type        = string
  description = "The address of the web app, without a slash at the end"
}

variable "alarm_email" {
  type = string
}

variable "more_secrets" {
  type        = set(string)
  default     = []
  description = "Create the secret first: a container that asks for a missing one doesn't start"
  validation {
    condition     = length(setsubtract(var.more_secrets, ["GOOGLE_CLIENT_SECRET", "TOKEN_KEY", "VAPID_PRIVATE_KEY"])) == 0
    error_message = "Only GOOGLE_CLIENT_SECRET, TOKEN_KEY and VAPID_PRIVATE_KEY."
  }
}

variable "ai_enabled" {
  type    = bool
  default = false
}

variable "mail_from" {
  type        = string
  default     = ""
  description = "Like: QuestBank <hello@example.com>. Empty: emails are only printed in the log"
}

variable "google_client_id" {
  type    = string
  default = ""
}

variable "cpu" {
  type    = string
  default = "256"
}

variable "memory" {
  type    = string
  default = "512"
}

variable "min_tasks" {
  type    = number
  default = 1
}

variable "max_tasks" {
  type    = number
  default = 2
}

variable "may_be_destroyed" {
  type        = bool
  default     = false
  description = "true lets Terraform delete a bucket that still has photos in it"
}
