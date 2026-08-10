"""Integration tests for the maintenance request API.

These run against real DynamoDB tables and a real S3 bucket, so LocalStack must
be up and `terraform apply` must have created the resources before running:

    docker run --rm -d -p 4566:4566 --name localstack localstack/localstack:4.4.0
    cd terraform && terraform apply && cd ..
    source .env.local
    pytest

Every test starts from empty tables -- see the clean_resources fixture -- so
they can run in any order and none depends on another's leftovers.
"""

import json

import pytest

import server

PM = {"X-User-Role": "pm"}
RENTER = {"X-User-Role": "renter"}


@pytest.fixture(autouse=True)
def clean_resources():
    """Empties both tables and the archive bucket before each test."""
    for item in server.scan_all(server.units_table):
        server.units_table.delete_item(
            Key={"building": item["building"], "unit": item["unit"]}
        )
    for item in server.scan_all(server.issues_table):
        server.issues_table.delete_item(
            Key={"unit_key": item["unit_key"], "id": item["id"]}
        )
    listing = server.s3.list_objects_v2(Bucket=server.ARCHIVE_BUCKET)
    for obj in listing.get("Contents", []):
        server.s3.delete_object(Bucket=server.ARCHIVE_BUCKET, Key=obj["Key"])
    yield


@pytest.fixture
def client():
    with server.app.test_client() as test_client:
        yield test_client


@pytest.fixture
def unit(client):
    """Creates breakwater/100 and returns its issues URL prefix."""
    response = client.post(
        "/buildings", headers=PM, json={"building": "breakwater", "unit": "100"}
    )
    assert response.status_code == 201
    return "/buildings/breakwater/units/100"


def open_issue(client, unit, description="leaky faucet"):
    """Opens one issue and returns its id."""
    response = client.post(
        f"{unit}/issues", headers=RENTER, json={"description": description}
    )
    assert response.status_code == 201
    return response.get_json()["id"]

def test_health_needs_no_role(client):
    assert client.get("/health").status_code == 200


def test_missing_role_header_rejected(client):
    assert client.get("/buildings").status_code == 401


def test_unrecognized_role_rejected(client):
    response = client.get("/buildings", headers={"X-User-Role": "landlord"})
    assert response.status_code == 401


def test_role_header_is_case_insensitive(client):
    response = client.get("/buildings", headers={"X-User-Role": "PM"})
    assert response.status_code == 200


def test_renter_cannot_create_building(client):
    response = client.post(
        "/buildings", headers=RENTER, json={"building": "b", "unit": "1"}
    )
    assert response.status_code == 403
    assert client.get("/buildings", headers=PM).get_json() == []


def test_renter_cannot_add_unit(client, unit):
    response = client.post(
        "/buildings/breakwater/units", headers=RENTER, json={"unit": "200"}
    )
    assert response.status_code == 403

def test_create_building(client):
    response = client.post(
        "/buildings", headers=PM, json={"building": "breakwater", "unit": "100"}
    )
    assert response.status_code == 201
    assert response.get_json() == {"building": "breakwater", "unit": "100"}


def test_building_and_unit_names_are_normalized(client):
    response = client.post(
        "/buildings", headers=PM, json={"building": "  BreakWater ", "unit": " 100 "}
    )
    assert response.get_json() == {"building": "breakwater", "unit": "100"}


def test_create_building_requires_both_fields(client):
    assert (
        client.post("/buildings", headers=PM, json={"building": "b"}).status_code == 400
    )
    assert client.post("/buildings", headers=PM, json={"unit": "1"}).status_code == 400
    assert client.post("/buildings", headers=PM).status_code == 400


def test_duplicate_building_rejected(client, unit):
    response = client.post(
        "/buildings", headers=PM, json={"building": "breakwater", "unit": "999"}
    )
    assert response.status_code == 409
    # The rejected unit must not have been created as a side effect.
    assert client.get("/buildings/breakwater/units", headers=PM).get_json() == ["100"]


def test_list_buildings_deduplicates(client, unit):
    client.post("/buildings/breakwater/units", headers=PM, json={"unit": "200"})
    assert client.get("/buildings", headers=PM).get_json() == ["breakwater"]

def test_add_unit(client, unit):
    response = client.post(
        "/buildings/breakwater/units", headers=PM, json={"unit": "200"}
    )
    assert response.status_code == 201
    assert client.get("/buildings/breakwater/units", headers=PM).get_json() == [
        "100",
        "200",
    ]


def test_duplicate_unit_rejected(client, unit):
    response = client.post(
        "/buildings/breakwater/units", headers=PM, json={"unit": "100"}
    )
    assert response.status_code == 409


def test_add_unit_to_unknown_building(client):
    response = client.post("/buildings/nowhere/units", headers=PM, json={"unit": "1"})
    assert response.status_code == 404


def test_list_units_unknown_building(client):
    assert client.get("/buildings/nowhere/units", headers=PM).status_code == 404

def test_open_issue(client, unit):
    response = client.post(
        f"{unit}/issues", headers=RENTER, json={"description": " leaky faucet "}
    )
    assert response.status_code == 201

    issue = response.get_json()
    assert issue["description"] == "leaky faucet"
    assert issue["status"] == "open"
    assert issue["renter_confirmed"] is False
    assert issue["pm_confirmed"] is False
    assert issue["opened_by"] == "renter"
    assert issue["unit_key"] == "breakwater#100"


def test_open_issue_requires_description(client, unit):
    assert (
        client.post(f"{unit}/issues", headers=RENTER, json={"description": "  "}).status_code
        == 400
    )
    assert client.post(f"{unit}/issues", headers=RENTER, json={}).status_code == 400


def test_open_issue_unknown_unit(client, unit):
    response = client.post(
        "/buildings/breakwater/units/999/issues",
        headers=RENTER,
        json={"description": "x"},
    )
    assert response.status_code == 404


def test_issues_are_scoped_to_their_unit(client, unit):
    """An issue in 100 must not appear when listing 200."""
    client.post("/buildings/breakwater/units", headers=PM, json={"unit": "200"})
    open_issue(client, unit)

    assert len(client.get(f"{unit}/issues", headers=PM).get_json()) == 1
    other = client.get("/buildings/breakwater/units/200/issues", headers=PM)
    assert other.get_json() == []


def test_status_filter(client, unit):
    open_issue(client, unit)
    assert len(client.get(f"{unit}/issues?status=open", headers=PM).get_json()) == 1
    assert client.get(f"{unit}/issues?status=closed", headers=PM).get_json() == []


def test_invalid_status_rejected(client, unit):
    assert client.get(f"{unit}/issues?status=pending", headers=PM).status_code == 400


def test_unknown_query_parameter_rejected(client, unit):
    assert client.get(f"{unit}/issues?limit=5", headers=PM).status_code == 400


def test_get_single_issue(client, unit):
    issue_id = open_issue(client, unit)
    response = client.get(f"{unit}/issues/{issue_id}", headers=PM)
    assert response.status_code == 200
    assert response.get_json()["id"] == issue_id


def test_get_unknown_issue(client, unit):
    assert client.get(f"{unit}/issues/does-not-exist", headers=PM).status_code == 404

def test_confirm_requires_boolean(client, unit):
    issue_id = open_issue(client, unit)
    url = f"{unit}/issues/{issue_id}"
    assert client.patch(url, headers=PM, json={"confirmed": "yes"}).status_code == 400
    assert client.patch(url, headers=PM, json={}).status_code == 400


def test_confirm_unknown_issue(client, unit):
    response = client.patch(
        f"{unit}/issues/does-not-exist", headers=PM, json={"confirmed": True}
    )
    assert response.status_code == 404


def test_renter_confirmation_alone_leaves_issue_open(client, unit):
    issue_id = open_issue(client, unit)
    response = client.patch(
        f"{unit}/issues/{issue_id}", headers=RENTER, json={"confirmed": True}
    )

    issue = response.get_json()
    assert issue["renter_confirmed"] is True
    assert issue["pm_confirmed"] is False
    assert issue["status"] == "open"


def test_pm_confirmation_alone_leaves_issue_open(client, unit):
    issue_id = open_issue(client, unit)
    issue = client.patch(
        f"{unit}/issues/{issue_id}", headers=PM, json={"confirmed": True}
    ).get_json()

    assert issue["pm_confirmed"] is True
    assert issue["renter_confirmed"] is False
    assert issue["status"] == "open"


def test_a_role_can_only_set_its_own_flag(client, unit):
    """The renter confirming twice should not confirm for PM."""
    issue_id = open_issue(client, unit)
    url = f"{unit}/issues/{issue_id}"

    client.patch(url, headers=RENTER, json={"confirmed": True})
    issue = client.patch(url, headers=RENTER, json={"confirmed": True}).get_json()

    assert issue["pm_confirmed"] is False
    assert issue["status"] == "open"


def test_both_confirmations_close_the_issue(client, unit):
    issue_id = open_issue(client, unit)
    url = f"{unit}/issues/{issue_id}"

    client.patch(url, headers=RENTER, json={"confirmed": True})
    issue = client.patch(url, headers=PM, json={"confirmed": True}).get_json()

    assert issue["status"] == "closed"
    assert client.get(f"{unit}/issues?status=closed", headers=PM).get_json() != []


def test_closing_writes_an_archive_matching_the_record(client, unit):
    issue_id = open_issue(client, unit)
    url = f"{unit}/issues/{issue_id}"

    client.patch(url, headers=RENTER, json={"confirmed": True})
    closed = client.patch(url, headers=PM, json={"confirmed": True}).get_json()

    key = f"breakwater#100/{issue_id}.json"
    archived = json.loads(
        server.s3.get_object(Bucket=server.ARCHIVE_BUCKET, Key=key)["Body"].read()
    )
    assert archived == closed


def test_reopening_removes_the_archive(client, unit):
    issue_id = open_issue(client, unit)
    url = f"{unit}/issues/{issue_id}"

    client.patch(url, headers=RENTER, json={"confirmed": True})
    client.patch(url, headers=PM, json={"confirmed": True})

    reopened = client.patch(url, headers=RENTER, json={"confirmed": False}).get_json()
    assert reopened["status"] == "open"

    listing = server.s3.list_objects_v2(Bucket=server.ARCHIVE_BUCKET)
    assert listing.get("Contents", []) == []


def test_updated_at_advances_on_confirmation(client, unit):
    issue_id = open_issue(client, unit)
    original = client.get(f"{unit}/issues/{issue_id}", headers=PM).get_json()

    confirmed = client.patch(
        f"{unit}/issues/{issue_id}", headers=PM, json={"confirmed": True}
    ).get_json()

    assert confirmed["created_at"] == original["created_at"]
    assert confirmed["updated_at"] > original["updated_at"]