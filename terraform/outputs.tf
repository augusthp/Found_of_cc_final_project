output "units_table_name" {
  description = "Name of the units table."
  value       = aws_dynamodb_table.units.name
}

output "issues_table_name" {
  description = "Name of the issues table."
  value       = aws_dynamodb_table.issues.name
}

output "archive_bucket_name" {
  description = "Name of the closed-issue archive bucket."
  value       = aws_s3_bucket.issues_archive.bucket
}

# Convenience: `terraform output -raw api_environment` prints exactly what the
# Flask app needs, so the names never drift between terraform and the app.
#
#   terraform output -raw api_environment > ../.env.local
#   source ../.env.local
output "api_environment" {
  description = "Shell exports connecting server.py to these resources."
  value       = <<-EOT
    export LOCALSTACK_ENDPOINT="${var.localstack_endpoint}"
    export UNITS_TABLE="${aws_dynamodb_table.units.name}"
    export ISSUES_TABLE="${aws_dynamodb_table.issues.name}"
    export ARCHIVE_BUCKET="${aws_s3_bucket.issues_archive.bucket}"
    export AWS_ACCESS_KEY_ID="test"
    export AWS_SECRET_ACCESS_KEY="test"
    export AWS_DEFAULT_REGION="${var.aws_region}"
  EOT
}
