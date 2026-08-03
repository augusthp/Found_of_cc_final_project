NO_SELECTION = ("none", "none")


buildings = {
    "breakwater": {
        "100": {
            "open issues": [
                {"issue": "leaky faucet", "renter_confirmed": False, "pm_confirmed": False},
                {"issue": "dishwasher", "renter_confirmed": False, "pm_confirmed": False}
            ],
            "closed issues": ["bathroom", "door"]
        }
    }
}


def get_unit(user_role):
    """Asks the user to select the unit and view open and closed issues"""
    building_count = 0
    if not buildings:
        if user_role == "renter":
            print("No Buildings listed")
            return NO_SELECTION
        print("No units/buildings, would you like to add a building y/n")
        user_add_build = input("> ")
        if user_add_build == "y":
            add_building("none", "none", user_role)
            return get_unit(user_role)
        return NO_SELECTION
    print("Building List:")
    for items in buildings.keys():
        print(">",items)
        building_count += 1
    if building_count >1:
        while True:
            user_building = input("Select Building: ").lower()
            if user_building in buildings:
                break
            print("building not found try again")
    else:
        user_building = items
    unit_count = 1
    for items in buildings[user_building]:
        print(">", items)
    while True:
        user_unit = input("Select Unit: ").lower()
        if user_unit in buildings[user_building]:
            break
        print("unit not found try again")
    return user_building, user_unit


def print_open_issues(building, unit):
    """prints just open issues"""
    if building == "none" and unit == "none":
        print("No buildings listed")
        return
    open_issues = buildings[building][unit]["open issues"]
    print(building, "unit", unit, "open issues:")
    issue_count = 1
    for issue in open_issues:
        status = []
        if issue["renter_confirmed"]:
            status.append("Marked close by renter")
        if issue["pm_confirmed"]:
            status.append("marked close by property manager")
        status_text = f" ({', '.join(status)})" if status else ""
        print(issue_count,":", issue["issue"] + status_text)
        issue_count += 1

def print_closed_issues(building, unit):
    """prints just closed issues"""
    if building == "none" and unit == "none":
        print("No buildings listed")
        return
    print(building, "unit", unit, " closed issues:")
    closed_issues = buildings[building][unit]["closed issues"]
    issue_count = 1
    for issues in closed_issues:
        print(issue_count, ":", issues)
        issue_count += 1

def print_unit_issues(building, unit):
    """Convient way to print both open and closed issues"""
    if building == "none" and unit == "none":
        print("No buildings listed")
        return
    print_open_issues(building, unit)
    print("======================")
    print_closed_issues(building, unit)
    return

def add_issue(building, unit):
    """Allows user to add an issues"""
    new_issue = input("Enter new issue: ")
    if new_issue == "" or new_issue == " ":
        return
    buildings[building][unit]["open issues"].append({
        "issue": new_issue,
        "renter_confirmed": False,
        "pm_confirmed": False
    })
    print(f'"{new_issue}" added to open issues')

def close_issue(building, unit, user_role):
    if building == "none" and unit == "none":
        print("No Buildings listed")
        return
    open_issues = buildings[building][unit]["open issues"]
    if not open_issues:
        print("No open issues for unit", unit)
        return

    print("Open issues")
    print_open_issues(building, unit)
    while True:
        user_choice = input("Enter issue number to close, type 0 to cancel: ")
        if user_choice == "0":
            return
        try:
            index = int(user_choice) - 1
            if 0 <= index <len(open_issues):
                break
            print("Number out of range, try again")
        except ValueError:
            print("Please enter numbers only")
    issue = open_issues[index]

    if user_role == "pm":
        issue["pm_confirmed"] = True
    elif user_role == "renter":
        issue["renter_confirmed"] = True

    if issue["pm_confirmed"] and issue["renter_confirmed"]:
        open_issues.pop(index)
        buildings[building][unit]["closed issues"].append(issue["issue"])
        print(f'"{issue["issue"]}" confirmed by both parties, moved to closed issues')
    else:
        print(f'"{issue["issue"]}" marked resolved by {user_role}, waiting on the other party to confirm')
        

def get_building_name(user_role):
    """prompts user to enter name of building to be added"""
    if user_role == "renter":
        return print("Sorry you do not have access to this feature")
    else:
        building_name = input("Enter building name: ")
        unit_name = input("Enter unit name: ")
        return building_name, unit_name

def add_building(building_name, unit_name, user_role):
    """adds user building to the building dict"""
    if user_role == "renter":
        return print("You do not have access to this feature")
    if building_name == "none":
        building_name, unit_name = get_building_name(user_role)
    if building_name in buildings:
        print("error: Building already exists")
        print("Multiple Buildings can not have the same name")
        view_buildings(user_role)
    print(f'"{building_name}" "{unit_name}" "has been added"')
    buildings[building_name] = {unit_name: {"open issues": [], "closed issues": []}}
    return print("buildings updated")

def add_unit(building_name, unit_name, user_role):
    """Adds unit to existing building. add building will be called if no existing buildings"""
    if user_role != "pm":
        print("You do not have access to this feature")
        return
    if not buildings:
        print("No buildings found, add building first")
        return add_building(building_name, unit_name, user_role)
    print("Building list:")
    for items in buildings:
        print(items)
    print("Select building")
    building_name = input("> ")
    if building_name not in buildings:
        print("Building not found, would you like the add this building? y/n")
        user_select = input("> ")
        user_select = user_select.lower()
        if user_select == "y":
            return add_building("none", "none", user_role)
        else:
            print("Type name again")
            return add_unit("none", "none", user_role)
    print(building_name, "type new unit name")
    unit_name = input("> ")
    if unit_name in buildings[building_name]:
        print("Unit already exists")
        return add_unit("non", "none", user_role)
    buildings[building_name][unit_name] = {"open issues": [], "closed issues": []}
    print(building_name," updated")
    for items in buildings[building_name][unit_name]:
        print(items)
    return

def view_buildings(user_role):
    """Prints Building names, unit names and open/closed issues"""
    if not buildings:
        print("No buildings to display")
        print("Add new buildings? y/n")
        user_select = input("> ").lower()
        if user_select == "y":
            return add_building("none", "none", user_role)
        else:
            return
    print("Building List:")
    building_count = 0
    for items in buildings:
        building_count += 1
        print(">",items)
    if building_count > 1:
        print("\nType building name to see options")
        user_building = input("> ")
        user_building = user_building.lower()
        while user_building not in buildings:
            print("Not found try again, 0 to exit")
            user_building = input("> ")
            user_building = user_building.lower()
            if user_building == "0":
                return
    user_building = items
    print(user_building, "Units:")
    for items in buildings[user_building]:
        print(">",items)
    print("type unit name to see open/closed issues")
    user_unit = input("> ").lower()
    while user_unit not in buildings[user_building]:
        print("Not found search again or type 0 to exit")
        user_unit = input("> ").lower()
        if user_unit == "0":
            return
        if user_unit in buildings[user_building]:
            break
    print_open_issues(user_building, user_unit)
    print("==================")
    print_closed_issues(user_building, user_unit)


        
def main():
    """gets user role info and shows main options menue"""
    user_role = "start"
    print("""
    log in as renter 1
    log in as Property Manager 2
    """)
    while user_role != "renter" and user_role != "pm":
        role_select = int(input("Enter Role > "))
        if role_select == 1:
            user_role = "renter"
        if role_select == 2:
            user_role = "pm"
    user_selction = 99
    while user_selction != 0:
        print(
        """make your selection
        1: View issues
        2: Open new issue
        3: close issue
        4: View buildings/units
        5: Add new building
        6: Add unit
        0: Exit""")
        try:
            user_selction = int(input("> "))
        except ValueError:
            print("Please Enter Numbers Only")
            continue
        match user_selction:
            case 1:
                building, unit = get_unit(user_role)
                print_unit_issues(building, unit)
                pause = input("press enter to go to home screen or 0 to quit")
                if pause == "0":
                    print("Logging Off")
                    return
            case 2:
                building, unit = get_unit(user_role)
                add_issue(building, unit)
            case 5:
                building_name = "none"
                unit_name = "none"
                add_building(building_name, unit_name, user_role)
            case 6:
                add_unit("none", "none", user_role)
            case 4:
                view_buildings(user_role)
                input("Press enter to view main menue")
            case 3:
                building, unit = get_unit(user_role)
                close_issue(building, unit, user_role)
                input("Press enter to view main menue")
            case 9:
                old_role = user_role
                if user_role == "renter":
                    user_role = "pm"
                else:
                    user_role = "renter"
                print("role switched from ", old_role, "to", user_role)
            case 0:
                print("Logging Off")
                return
if __name__ == "__main__":
    main()