variable "sandbox_account_id" {
  type        = string
  description = "The 12-digit ID of the disposable AWS account."
  validation {
    condition     = can(regex("^[0-9]{12}$", var.sandbox_account_id))
    error_message = "Set the sandbox account ID to exactly 12 digits."
  }
}
variable "region" {
  type    = string
  default = "us-east-2"
}
variable "alert_email" {
  type        = string
  description = "Owner of the demo. Confirm the SNS subscription after deployment."
}
variable "enable_security_services" {
  type        = bool
  default     = false
  description = "Enable GuardDuty and Security Hub CSPM in this unused sandbox region."
}
