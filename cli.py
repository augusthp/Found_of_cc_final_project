import os
import sys

import requests

API_URL = os.environ.get("API_URL", "http://127.0.0.1:5000")
TIMEOUT = 10


class ApiError(Exception):
    """The API answered, but refused the request."""


def call(method, path, role, body=None):
    """One HTTP request, with the role header attached and errors normalized."""
    try:
        response = requests.request(
            method,
            API_URL + path,
            headers={"X-User-Role": role},
            json=body,
            timeout=TIMEOUT,
        )
    except requests.exceptions.ConnectionError:
        print(f"\nCannot reach the API at {API_URL}")
        print("Start it in another terminal with: python server.py")
        sys.exit(1)

    if response.status_code == 204:
        return None

    try:
        payload = response.json()
    except ValueError:
        raise ApiError(f"unexpected response ({response.status_code})")

    if not response.ok:
        raise ApiError(payload.get("error", "request failed"))
    return payload


def ask(prompt):
    """input() that treats end-of-input as a quit rather than a crash."""
    try:
        return input(prompt)
    except EOFError:
        print()
        sys.exit(0)

def choose_building(role):
    """Lists buildings and returns the chosen name, or None."""
    buildings = call("GET", "/buildings", role)
    if not buildings:
        print("No buildings listed yet")
        return None

    if len(buildings) == 1:
        return buildings[0]

    print("Building list:")
    for name in buildings:
        print(">", name)

    while True:
        choice = ask("Select building (0 to cancel): ").strip().lower()
        if choice == "0":
            return None
        if choice in buildings:
            return choice
        print("Building not found, try again")


def choose_unit(role, building):
    """Lists the units in a building and returns the chosen one, or None."""
    units = call("GET", f"/buildings/{building}/units", role)
    if not units:
        print("No units in", building)
        return None

    if len(units) == 1:
        return units[0]

    print(building, "units:")
    for name in units:
        print(">", name)

    while True:
        choice = ask("Select unit (0 to cancel): ").strip().lower()
        if choice == "0":
            return None
        if choice in units:
            return choice
        print("Unit not found, try again")


def choose_location(role):
    """Building and unit together, since most actions need both."""
    building = choose_building(role)
    if building is None:
        return None, None
    return building, choose_unit(role, building)


def fetch_issues(role, building, unit, status=None):
    path = f"/buildings/{building}/units/{unit}/issues"
    if status:
        path += f"?status={status}"
    return call("GET", path, role)

def describe(issue):
    """Adds a sign-off note to an open issue's description."""
    signed = []
    if issue["renter_confirmed"]:
        signed.append("Closed by renter")
    if issue["pm_confirmed"]:
        signed.append("closed by manager")
    return issue["description"] + (f" ({', '.join(signed)})" if signed else "")


def print_issues(role, building, unit):
    issues = fetch_issues(role, building, unit)
    open_issues = [i for i in issues if i["status"] == "open"]
    closed_issues = [i for i in issues if i["status"] == "closed"]

    print(f"\n{building} unit {unit} open issues:")
    if not open_issues:
        print("  none")
    for number, issue in enumerate(open_issues, start=1):
        print(f"  {number} : {describe(issue)}")

    print("======================")
    print(f"{building} unit {unit} closed issues:")
    if not closed_issues:
        print("  none")
    for number, issue in enumerate(closed_issues, start=1):
        print(f"  {number} : {issue['description']}")


def view_issues(role):
    building, unit = choose_location(role)
    if unit is None:
        return
    print_issues(role, building, unit)


def open_issue(role):
    building, unit = choose_location(role)
    if unit is None:
        return

    description = ask("Describe the issue: ").strip()
    if not description:
        print("Cancelled")
        return

    issue = call(
        "POST",
        f"/buildings/{building}/units/{unit}/issues",
        role,
        {"description": description},
    )
    print(f'"{issue["description"]}" logged for {building} unit {unit}')


def close_issue(role):
    building, unit = choose_location(role)
    if unit is None:
        return

    open_issues = fetch_issues(role, building, unit, status="open")
    if not open_issues:
        print("No open issues for unit", unit)
        return

    print("\nOpen issues:")
    for number, issue in enumerate(open_issues, start=1):
        print(f"  {number} : {describe(issue)}")

    while True:
        choice = ask("Enter issue number to sign off, 0 to cancel: ").strip()
        if choice == "0":
            return
        try:
            index = int(choice) - 1
        except ValueError:
            print("Please enter numbers only")
            continue
        if 0 <= index < len(open_issues):
            break
        print("Number out of range, try again")

    issue = open_issues[index]
    updated = call(
        "PATCH",
        f"/buildings/{building}/units/{unit}/issues/{issue['id']}",
        role,
        {"confirmed": True},
    )

    if updated["status"] == "closed":
        print(f'"{updated["description"]}" confirmed by both parties, moved to closed issues')
    else:
        other = "manager" if role == "renter" else "renter"
        print(f'"{updated["description"]}" marked resolved by {role}, waiting on the {other} to confirm')


def view_buildings(role):
    buildings = call("GET", "/buildings", role)
    if not buildings:
        print("No buildings to display")
        return

    print("Building list:")
    for name in buildings:
        print(">", name)
        for unit in call("GET", f"/buildings/{name}/units", role):
            issues = fetch_issues(role, name, unit)
            open_count = sum(1 for i in issues if i["status"] == "open")
            closed_count = len(issues) - open_count
            print(f"    unit {unit}: {open_count} open, {closed_count} closed")


def add_building(role):
    if role == "renter":
        print("Role" , role, "can't perform this action")
        return
    name = ask("Enter building name: ").strip()
    unit = ask("Enter first unit name: ").strip()
    if not name or not unit:
        print("Cancelled")
        return
    created = call("POST", "/buildings", role, {"building": name, "unit": unit})
    print(f'"{created["building"]}" unit "{created["unit"]}" has been added')


def add_unit(role):
    building = choose_building(role)
    if building is None:
        return
    unit = ask("Enter new unit name: ").strip()
    if not unit:
        print("Cancelled")
        return
    created = call("POST", f"/buildings/{building}/units", role, {"unit": unit})
    print(f'"{created["unit"]}" added to {created["building"]}')

MENU = """
Make your selection
    1: View issues
    2: Open new issue
    3: Close issue
    4: View buildings/units
    5: Add new building
    6: Add unit
    9: Switch role
    0: Exit"""

ACTIONS = {
    1: view_issues,
    2: open_issue,
    3: close_issue,
    4: view_buildings,
    5: add_building,
    6: add_unit,
}


def log_in():
    print("""
    Log in as renter    1
    Log in as Property Manager    2""")
    while True:
        choice = ask("Enter role > ").strip()
        if choice == "1":
            return "renter"
        if choice == "2":
            return "pm"
        print("Enter 1 or 2")


def main():
    print(f"Maintenance log client -- talking to {API_URL}")
    role = log_in()

    while True:
        print(MENU)
        print(f"    [signed in as {role}]")
        choice = ask("> ").strip()

        if choice == "0":
            print("Logging off")
            return

        if choice == "9":
            role = "pm" if role == "renter" else "renter"
            print("Role switched to", role)
            continue

        try:
            action = ACTIONS[int(choice)]
        except (ValueError, KeyError):
            print("Not a valid option")
            continue

        try:
            action(role)
        except ApiError as err:
            print("Error:", err)
        ask("\n press enter to go back to main menu")


if __name__ == "__main__":
    main()