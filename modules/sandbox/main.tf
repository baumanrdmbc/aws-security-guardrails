variable "name" { type = string }
resource "aws_s3_bucket" "sandbox" {
  bucket        = var.name
  force_destroy = false
}
resource "aws_s3_bucket_public_access_block" "sandbox" {
  bucket                  = aws_s3_bucket.sandbox.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = false
  restrict_public_buckets = true
}
resource "aws_s3_bucket_ownership_controls" "sandbox" {
  bucket = aws_s3_bucket.sandbox.id
  rule { object_ownership = "BucketOwnerEnforced" }
}
output "name" { value = aws_s3_bucket.sandbox.id }
output "arn" { value = aws_s3_bucket.sandbox.arn }
