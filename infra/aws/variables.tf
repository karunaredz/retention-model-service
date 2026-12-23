variable "name" {
  description = "Name used for every resource."
  type        = string
  default     = "retention-model"
}

variable "region" {
  description = "AWS region."
  type        = string
  default     = "ap-southeast-2"
}

variable "image_tag" {
  description = "Tag of the image in the ECR repository to run. Set by scripts/deploy_aws.sh."
  type        = string
  default     = ""
}

variable "alert_email" {
  description = "Email address for budget alerts."
  type        = string
}

variable "monthly_budget_usd" {
  description = "Monthly cost budget; alerts at 80% of actual and 100% of forecast spend."
  type        = number
  default     = 5
}

variable "memory_mb" {
  description = "Lambda memory. More memory also means more CPU."
  type        = number
  default     = 1024
}

variable "throttle_rate" {
  description = "Steady-state requests per second allowed through the API."
  type        = number
  default     = 5
}

variable "throttle_burst" {
  description = "Burst of requests allowed through the API."
  type        = number
  default     = 10
}

variable "log_retention_days" {
  description = "How long to keep Lambda and API logs."
  type        = number
  default     = 14
}
