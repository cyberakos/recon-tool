variable "region" {
  type    = string
  default = "eu-central-1"
}

variable "project" {
  type    = string
  default = "recon-tool"
}

variable "image_tag" {
  type        = string
  description = "Docker image tag in ECR to deploy (the CI uses the git SHA)"
  default     = "latest"
}

variable "alert_email" {
  type        = string
  default     = ""
  description = "Optional e-mail for CloudWatch alarm notifications"
}

variable "gemini_model" {
  type    = string
  default = "gemini-3.1-flash-lite"
}