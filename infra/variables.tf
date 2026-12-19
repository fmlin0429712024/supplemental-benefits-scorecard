variable "project_id" {
  type = string
}
variable "project_number" {
  type = string
}
variable "region" {
  type    = string
  default = "us-central1"
}
variable "env" {
  type    = string
  default = "dev"
}
variable "github_repo" {
  type        = string
  description = "owner/repo allowed to deploy"
}
variable "billing_account" {
  type = string
}
variable "monthly_budget_usd" {
  type    = number
  default = 20
}
variable "manage_budget" {
  type        = bool
  default     = false
  description = "true only where no budget exists yet (the bootstrap script already made one in dev)"
}
