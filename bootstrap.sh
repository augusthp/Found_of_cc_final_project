#!/usr/bin/env bash
#
# Creates the DynamoDB tables and S3 bucket the API expects, in LocalStack.
# Safe to run repeatedly -- existing resources are left alone.
#
# Usage:  ./bootstrap.sh
#
# NOTE: this is a stopgap for local development. The final project requires
# terraform, which will replace this script -- the resource definitions below
# are what the .tf files need to declare.

set -euo pipefail

ENDPOINT="${LOCALSTACK_ENDPOINT:-http://localhost:4566}"
UNITS_TABLE="${UNITS_TABLE:-units}"
ISSUES_TABLE="${ISSUES_TABLE:-issues}"
ARCHIVE_BUCKET="${ARCHIVE_BUCKET:-issues-archive}"

export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test
export AWS_DEFAULT_REGION=us-east-1

aws_local() {
    aws --endpoint-url="$ENDPOINT" "$@"
}

if ! curl -sf "$ENDPOINT/_localstack/health" >/dev/null; then
    echo "ERROR: nothing responding at $ENDPOINT"
    echo "Start LocalStack first:"
    echo "  docker run --rm -d -p 4566:4566 --name localstack localstack/localstack"
    exit 1
fi

create_table() {
    local name="$1" hash_key="$2" range_key="$3"

    if aws_local dynamodb describe-table --table-name "$name" >/dev/null 2>&1; then
        echo "table '$name' already exists, skipping"
        return
    fi

    aws_local dynamodb create-table \
        --table-name "$name" \
        --attribute-definitions \
            "AttributeName=$hash_key,AttributeType=S" \
            "AttributeName=$range_key,AttributeType=S" \
        --key-schema \
            "AttributeName=$hash_key,KeyType=HASH" \
            "AttributeName=$range_key,KeyType=RANGE" \
        --billing-mode PAY_PER_REQUEST \
        --no-cli-pager >/dev/null

    aws_local dynamodb wait table-exists --table-name "$name"
    echo "created table '$name' (partition: $hash_key, sort: $range_key)"
}

create_table "$UNITS_TABLE" building unit
create_table "$ISSUES_TABLE" unit_key id

if aws_local s3api head-bucket --bucket "$ARCHIVE_BUCKET" >/dev/null 2>&1; then
    echo "bucket '$ARCHIVE_BUCKET' already exists, skipping"
else
    aws_local s3api create-bucket --bucket "$ARCHIVE_BUCKET" --no-cli-pager >/dev/null
    echo "created bucket '$ARCHIVE_BUCKET'"
fi

echo
echo "Ready. Start the API with:  python server.py"