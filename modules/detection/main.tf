variable "name" { type = string }
variable "account" { type = string }
variable "region" { type = string }
variable "sandbox_bucket" { type = string }
variable "enable_security_services" { type = bool }

resource "aws_s3_bucket" "records" {
  bucket = "aj-guardrail-config-${var.account}-${var.region}"
  # Config writes its history here. This bucket exists solely for disposable demo records.
  force_destroy = true
}
resource "aws_s3_bucket_public_access_block" "records" {
  bucket                  = aws_s3_bucket.records.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}
resource "aws_iam_role" "recorder" {
  name_prefix = "lab-config-recorder-"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "config.amazonaws.com" }, Action = "sts:AssumeRole", Condition = { StringEquals = { "AWS:SourceAccount" = var.account } } }]
  })
}
resource "aws_iam_role_policy_attachment" "config" {
  role       = aws_iam_role.recorder.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWS_ConfigRole"
}
resource "aws_iam_role_policy" "delivery" {
  role = aws_iam_role.recorder.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetBucketAcl", "s3:ListBucket", "s3:GetBucketLocation"], Resource = aws_s3_bucket.records.arn },
      { Effect = "Allow", Action = "s3:PutObject", Resource = "${aws_s3_bucket.records.arn}/AWSLogs/${var.account}/Config/*" }
    ]
  })
}
resource "aws_config_configuration_recorder" "lab" {
  name     = var.name
  role_arn = aws_iam_role.recorder.arn
  recording_group {
    all_supported                 = false
    include_global_resource_types = false
    resource_types                = ["AWS::S3::Bucket"]
  }
  depends_on = [aws_iam_role_policy_attachment.config]
}
resource "aws_config_delivery_channel" "lab" {
  name           = var.name
  s3_bucket_name = aws_s3_bucket.records.id
  depends_on     = [aws_config_configuration_recorder.lab, aws_iam_role_policy.delivery, aws_s3_bucket_public_access_block.records]
}
resource "aws_config_configuration_recorder_status" "lab" {
  name       = aws_config_configuration_recorder.lab.name
  is_enabled = true
  depends_on = [aws_config_delivery_channel.lab]
}
resource "aws_config_config_rule" "guard" {
  name = var.name
  source {
    owner             = "AWS"
    source_identifier = "S3_BUCKET_LEVEL_PUBLIC_ACCESS_PROHIBITED"
  }
  scope {
    compliance_resource_types = ["AWS::S3::Bucket"]
    compliance_resource_id    = var.sandbox_bucket
  }
  depends_on = [aws_config_configuration_recorder_status.lab]
}
resource "aws_guardduty_detector" "lab" {
  count  = var.enable_security_services ? 1 : 0
  enable = true
}
resource "aws_securityhub_account" "lab" {
  count                    = var.enable_security_services ? 1 : 0
  enable_default_standards = false
}
output "rule_name" { value = aws_config_config_rule.guard.name }
