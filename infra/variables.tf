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
variable "envs" {
  type        = set(string)
  default     = ["dev", "prod"]
  description = "Environments, side by side in one project (a real company would use one project each)"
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
variable "alert_email" {
  type        = string
  description = "Who is told when a delivery set misses its deadline"
}
variable "deadline_cron" {
  type        = string
  default     = "0 9 * * 1" # Mondays 09:00: last week's set must be complete
  description = "When to check for incomplete delivery sets (Cloud Scheduler cron)"
}
variable "time_zone" {
  type    = string
  default = "America/Chicago"
}
