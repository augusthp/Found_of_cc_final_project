terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.12.0"
    }
  }
}

# LocalStack does not verify credentials, but the provider still insists on
# finding some, so they are hardcoded to dummy values here. The skip_* flags
# turn off the calls the provider would normally make to real AWS endpoints
# (STS for identity, the EC2 metadata service for region discovery) -- none of
# which exist locally, and each of which would otherwise stall on a timeout.
provider "aws" {
  region     = var.aws_region
  access_key = "test"
  secret_key = "test"

  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true

  endpoints {
    dynamodb = var.localstack_endpoint
    s3       = var.localstack_endpoint
  }
}

# Buildings and units that exist. One item per unit; a building is simply the
# set of items sharing a partition key, which is why there is no separate
# buildings table. Querying one partition returns every unit in a building.
resource "aws_dynamodb_table" "units" {
  name         = var.units_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "building"
  range_key    = "unit"

  attribute {
    name = "building"
    type = "S"
  }

  attribute {
    name = "unit"
    type = "S"
  }

  tags = local.tags
}

# Maintenance issues. The partition key is "building#unit" so that the dominant
# access pattern -- every issue for one unit -- is a single query against one
# partition rather than a full-table scan. The sort key is a uuid4, which keeps
# ids unique without coordination.
#
# Only key attributes are declared. DynamoDB is schemaless for everything else,
# so description, status, the two confirmation booleans, and the timestamps are
# written by the application without appearing here.
resource "aws_dynamodb_table" "issues" {
  name         = var.issues_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "unit_key"
  range_key    = "id"

  attribute {
    name = "unit_key"
    type = "S"
  }

  attribute {
    name = "id"
    type = "S"
  }

  tags = local.tags
}

# A JSON snapshot of each issue at the moment both parties confirmed it closed.
# force_destroy lets `terraform destroy` remove the bucket even with objects in
# it -- appropriate for a local dev bucket, and something to reconsider before
# pointing this at real AWS.
resource "aws_s3_bucket" "issues_archive" {
  bucket        = var.archive_bucket_name
  force_destroy = true

  tags = local.tags
}

locals {
  tags = {
    Project     = "maintenance-request-api"
    Environment = "local"
    ManagedBy   = "terraform"
  }
}
