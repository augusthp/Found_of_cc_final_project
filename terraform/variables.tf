# Defaults match the fallback values in server.py, so the API works with no
# environment variables set at all. Override any of these in terraform.tfvars
# or with -var if you need to.

variable "aws_region" {
  description = "Region to create resources in. LocalStack ignores this, but the provider requires it."
  type        = string
  default     = "us-east-1"
}

variable "localstack_endpoint" {
  description = "Base URL LocalStack is listening on."
  type        = string
  default     = "http://localhost:4566"
}

variable "units_table_name" {
  description = "DynamoDB table holding buildings and units."
  type        = string
  default     = "units"
}

variable "issues_table_name" {
  description = "DynamoDB table holding maintenance issues."
  type        = string
  default     = "issues"
}

variable "archive_bucket_name" {
  description = "S3 bucket holding JSON snapshots of closed issues."
  type        = string
  default     = "issues-archive"
}
