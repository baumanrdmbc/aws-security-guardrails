locals {
  name    = "lab-s3-guardrail"
  account = var.sandbox_account_id
}
module "sandbox" {
  source = "./modules/sandbox"
  name   = "aj-guardrail-demo-${local.account}-${var.region}"
}
module "detection" {
  source                   = "./modules/detection"
  name                     = local.name
  account                  = local.account
  region                   = var.region
  sandbox_bucket           = module.sandbox.name
  enable_security_services = var.enable_security_services
}
data "archive_file" "function" {
  type        = "zip"
  source_file = "${path.module}/lambda/remediate.py"
  output_path = "${path.module}/.terraform/remediate.zip"
}
resource "aws_sns_topic" "alerts" { name = local.name }
resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
resource "aws_cloudwatch_log_group" "function" {
  name              = "/aws/lambda/${local.name}"
  retention_in_days = 7
}
resource "aws_iam_role" "function" {
  name_prefix = "lab-s3-guardrail-"
  assume_role_policy = jsonencode({
    Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}
resource "aws_iam_role_policy" "function" {
  role = aws_iam_role.function.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetBucketPublicAccessBlock", "s3:PutBucketPublicAccessBlock"], Resource = module.sandbox.arn },
      { Effect = "Allow", Action = "sns:Publish", Resource = aws_sns_topic.alerts.arn },
      { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.function.arn}:*" }
    ]
  })
}
resource "aws_lambda_function" "repair" {
  function_name    = local.name
  role             = aws_iam_role.function.arn
  filename         = data.archive_file.function.output_path
  source_code_hash = data.archive_file.function.output_base64sha256
  runtime          = "python3.12"
  handler          = "remediate.handler"
  timeout          = 30
  environment {
    variables = {
      TARGET_BUCKET = module.sandbox.name
      OWNER         = local.account
      RULE_NAME     = module.detection.rule_name
      TOPIC_ARN     = aws_sns_topic.alerts.arn
    }
  }
  depends_on = [aws_iam_role_policy.function]
}
resource "aws_cloudwatch_event_rule" "noncompliant" {
  name = local.name
  event_pattern = jsonencode({
    source        = ["aws.config"]
    "detail-type" = ["Config Rules Compliance Change"]
    account       = [local.account]
    region        = [var.region]
    detail = {
      configRuleName      = [module.detection.rule_name]
      resourceType        = ["AWS::S3::Bucket"]
      resourceId          = [module.sandbox.name]
      newEvaluationResult = { complianceType = ["NON_COMPLIANT"] }
    }
  })
}
resource "aws_lambda_permission" "events" {
  statement_id   = "SandboxConfigRule"
  action         = "lambda:InvokeFunction"
  function_name  = aws_lambda_function.repair.function_name
  principal      = "events.amazonaws.com"
  source_arn     = aws_cloudwatch_event_rule.noncompliant.arn
  source_account = local.account
}
resource "aws_cloudwatch_event_target" "repair" {
  rule       = aws_cloudwatch_event_rule.noncompliant.name
  arn        = aws_lambda_function.repair.arn
  depends_on = [aws_lambda_permission.events]
}
