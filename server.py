"""Maintenance request API.

A text-only service that lets renters open maintenance issues and lets renters
and property managers each confirm that an issue is resolved. An issue is only
moved to "closed" once both parties have confirmed it.

Storage:
  - DynamoDB table "units"  -- the buildings/units that exist
        partition key: building (S)
        sort key:      unit (S)
  - DynamoDB table "issues" -- maintenance issues
        partition key: unit_key (S)   e.g. "breakwater#100"
        sort key:      id (S)         a uuid4
  - S3 bucket "issues-archive" -- a JSON snapshot of each fully closed issue,
        written at close time and removed if the issue is reopened.
"""

import json
import os
import uuid
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Attr, Key
from flask import Flask, jsonify, request

app = Flask(__name__)

LOCALSTACK_ENDPOINT = os.environ.get("LOCALSTACK_ENDPOINT", "http://localhost:4566")
UNITS_TABLE = os.environ.get("UNITS_TABLE", "units")
ISSUES_TABLE = os.environ.get("ISSUES_TABLE", "issues")
ARCHIVE_BUCKET = os.environ.get("ARCHIVE_BUCKET", "issues-archive")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

dynamodb = boto3.resource(
    "dynamodb",
    endpoint_url=LOCALSTACK_ENDPOINT,
    aws_access_key_id="test",
    aws_secret_access_key="test",
    region_name=AWS_REGION,
)
units_table = dynamodb.Table(UNITS_TABLE)
issues_table = dynamodb.Table(ISSUES_TABLE)

s3 = boto3.client(
    "s3",
    endpoint_url=LOCALSTACK_ENDPOINT,
    aws_access_key_id="test",
    aws_secret_access_key="test",
    region_name=AWS_REGION,
)

PM = "pm"
RENTER = "renter"
ROLES = (PM, RENTER)

OPEN = "open"
CLOSED = "closed"
STATUSES = (OPEN, CLOSED)

def error(message, code):
    """Every failure path returns the same JSON shape."""
    return jsonify({"error": message}), code


def now():
    """UTC timestamp as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


def normalize(value):
    """Building and unit names are case-insensitive and whitespace-trimmed."""
    return value.strip().lower()


def unit_key(building, unit):
    """Builds the issues-table partition key for one unit."""
    return f"{building}#{unit}"


def require_role(*allowed):
    """Reads and validates the X-User-Role header.

    Returns (role, None) on success or (None, response) on failure, so callers
    can write:  role, denied = require_role("pm")
    """
    role = (request.headers.get("X-User-Role") or "").strip().lower()
    if role not in ROLES:
        return None, error("X-User-Role header must be 'pm' or 'renter'", 401)
    if role not in allowed:
        return None, error(f"role '{role}' cannot perform this action", 403)
    return role, None


def scan_all(table, **kwargs):
    """Scan that follows pagination instead of silently dropping later pages."""
    items = []
    while True:
        response = table.scan(**kwargs)
        items.extend(response["Items"])
        if "LastEvaluatedKey" not in response:
            return items
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]


def query_all(table, **kwargs):
    """Query that follows pagination."""
    items = []
    while True:
        response = table.query(**kwargs)
        items.extend(response["Items"])
        if "LastEvaluatedKey" not in response:
            return items
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]


def units_in_building(building):
    """All unit records for one building. Empty list means no such building."""
    return query_all(units_table, KeyConditionExpression=Key("building").eq(building))


def unit_exists(building, unit):
    response = units_table.get_item(Key={"building": building, "unit": unit})
    return "Item" in response


def reject_unknown_params(allowed):
    """Mirrors the query-string validation from the project 3 API."""
    if not set(request.args.keys()).issubset(allowed):
        unexpected = sorted(set(request.args.keys()) - set(allowed))
        return error(f"unexpected query parameters: {', '.join(unexpected)}", 400)
    return None


@app.route("/health", methods=["GET"])
def health():
    """Unauthenticated liveness probe for a load balancer or container check."""
    return jsonify({"status": "ok"}), 200


@app.route("/buildings", methods=["GET"])
def list_buildings():
    """Both roles may see the list of buildings."""
    _, denied = require_role(PM, RENTER)
    if denied:
        return denied

    items = scan_all(units_table, ProjectionExpression="building")
    return jsonify(sorted({item["building"] for item in items})), 200


@app.route("/buildings", methods=["POST"])
def create_building():
    """PM only. Creates a building along with its first unit."""
    _, denied = require_role(PM)
    if denied:
        return denied

    data = request.get_json(silent=True) or {}
    building = data.get("building")
    unit = data.get("unit")
    if not building or not str(building).strip():
        return error("'building' is required", 400)
    if not unit or not str(unit).strip():
        return error("'unit' is required", 400)

    building = normalize(str(building))
    unit = normalize(str(unit))

    if units_in_building(building):
        return error("building already exists; add a unit to it instead", 409)

    units_table.put_item(Item={"building": building, "unit": unit})
    return jsonify({"building": building, "unit": unit}), 201


@app.route("/buildings/<building>/units", methods=["GET"])
def list_units(building):
    """Both roles may list the units in a building."""
    _, denied = require_role(PM, RENTER)
    if denied:
        return denied

    building = normalize(building)
    items = units_in_building(building)
    if not items:
        return error("building not found", 404)
    return jsonify(sorted(item["unit"] for item in items)), 200


@app.route("/buildings/<building>/units", methods=["POST"])
def create_unit(building):
    """PM only. Adds a unit to a building that already exists."""
    _, denied = require_role(PM)
    if denied:
        return denied

    data = request.get_json(silent=True) or {}
    unit = data.get("unit")
    if not unit or not str(unit).strip():
        return error("'unit' is required", 400)

    building = normalize(building)
    unit = normalize(str(unit))

    if not units_in_building(building):
        return error("building not found", 404)
    if unit_exists(building, unit):
        return error("unit already exists", 409)

    units_table.put_item(Item={"building": building, "unit": unit})
    return jsonify({"building": building, "unit": unit}), 201

@app.route("/buildings/<building>/units/<unit>/issues", methods=["GET"])
def list_issues(building, unit):
    """Lists issues for one unit. Optional ?status=open or ?status=closed."""
    _, denied = require_role(PM, RENTER)
    if denied:
        return denied

    bad_params = reject_unknown_params({"status"})
    if bad_params:
        return bad_params

    building = normalize(building)
    unit = normalize(unit)
    if not unit_exists(building, unit):
        return error("unit not found", 404)

    kwargs = {"KeyConditionExpression": Key("unit_key").eq(unit_key(building, unit))}
    status = request.args.get("status")
    if status is not None:
        status = normalize(status)
        if status not in STATUSES:
            return error("'status' must be 'open' or 'closed'", 400)
        kwargs["FilterExpression"] = Attr("status").eq(status)

    issues = query_all(issues_table, **kwargs)
    issues.sort(key=lambda issue: issue.get("created_at", ""))
    return jsonify(issues), 200


@app.route("/buildings/<building>/units/<unit>/issues", methods=["POST"])
def create_issue(building, unit):
    """Opens a new maintenance issue. Either role may report one."""
    role, denied = require_role(PM, RENTER)
    if denied:
        return denied

    data = request.get_json(silent=True) or {}
    description = data.get("description")
    if not description or not str(description).strip():
        return error("'description' is required", 400)

    building = normalize(building)
    unit = normalize(unit)
    if not unit_exists(building, unit):
        return error("unit not found", 404)

    timestamp = now()
    issue = {
        "unit_key": unit_key(building, unit),
        "id": str(uuid.uuid4()),
        "building": building,
        "unit": unit,
        "description": str(description).strip(),
        "status": OPEN,
        "renter_confirmed": False,
        "pm_confirmed": False,
        "opened_by": role,
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    issues_table.put_item(Item=issue)
    return jsonify(issue), 201


@app.route("/buildings/<building>/units/<unit>/issues/<issue_id>", methods=["GET"])
def get_issue(building, unit, issue_id):
    """Fetches one issue by id."""
    _, denied = require_role(PM, RENTER)
    if denied:
        return denied

    building = normalize(building)
    unit = normalize(unit)
    response = issues_table.get_item(
        Key={"unit_key": unit_key(building, unit), "id": issue_id}
    )
    if "Item" not in response:
        return error("issue not found", 404)
    return jsonify(response["Item"]), 200


@app.route("/buildings/<building>/units/<unit>/issues/<issue_id>", methods=["PATCH"])
def confirm_issue(building, unit, issue_id):
    """Sets the caller's confirmation flag on an issue.

    Body: {"confirmed": true} to mark resolved, {"confirmed": false} to mark it
    still ongoing. The role in the header decides which flag is written, so a
    renter can never mark for the property manager or the reverse. The issue
    closes only when both flags are true, and clearing either one reopens it.
    """
    role, denied = require_role(PM, RENTER)
    if denied:
        return denied

    data = request.get_json(silent=True) or {}
    if not isinstance(data.get("confirmed"), bool):
        return error("body must include boolean 'confirmed'", 400)

    building = normalize(building)
    unit = normalize(unit)
    key = {"unit_key": unit_key(building, unit), "id": issue_id}
    response = issues_table.get_item(Key=key)
    if "Item" not in response:
        return error("issue not found", 404)

    issue = response["Item"]
    was_closed = issue.get("status") == CLOSED

    issue["pm_confirmed" if role == PM else "renter_confirmed"] = data["confirmed"]
    issue["status"] = (
        CLOSED if issue["pm_confirmed"] and issue["renter_confirmed"] else OPEN
    )
    issue["updated_at"] = now()
    issues_table.put_item(Item=issue)

    archive_key = f"{issue['unit_key']}/{issue['id']}.json"
    if issue["status"] == CLOSED:
        s3.put_object(
            Bucket=ARCHIVE_BUCKET,
            Key=archive_key,
            Body=json.dumps(issue),
            ContentType="application/json",
        )
    elif was_closed:
        # Reopened, so the archived snapshot is no longer accurate.
        s3.delete_object(Bucket=ARCHIVE_BUCKET, Key=archive_key)

    return jsonify(issue), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True)