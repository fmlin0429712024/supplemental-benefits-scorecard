# Alert on gross usage. Credits excluded on purpose: with credits counted the net cost
# reads $0 and an alert never fires, which is how idle resources burn credits unnoticed.
resource "google_billing_budget" "scorecard" {
  count           = var.manage_budget ? 1 : 0
  billing_account = var.billing_account
  display_name    = "scorecard-${var.project_id}"
  budget_filter {
    projects               = ["projects/${var.project_number}"]
    credit_types_treatment = "EXCLUDE_ALL_CREDITS"
  }
  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }
  threshold_rules { threshold_percent = 0.5 }
  threshold_rules { threshold_percent = 1.0 }
}
