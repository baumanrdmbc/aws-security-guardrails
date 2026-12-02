output "sandbox_bucket" { value = module.sandbox.name }
output "rule_name" { value = module.detection.rule_name }
output "log_group" { value = aws_cloudwatch_log_group.function.name }
output "alert_topic" { value = aws_sns_topic.alerts.arn }
output "region" { value = var.region }
output "account" { value = var.sandbox_account_id }
