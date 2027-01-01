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
