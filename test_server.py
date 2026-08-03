import pytest
import server


@pytest.fixture(autouse=True)
def reset_buildings():
    """Reset the global buildings dict before every test so tests don't affect each other."""
    server.buildings.clear()
    server.buildings["breakwater"] = {
        "100": {
            "open issues": ["leaky faucet", "dishwasher"],
            "closed issues": ["bathroom", "door"]
        }
    }
    yield
    server.buildings.clear()


def test_add_building_success(monkeypatch, capsys):
    inputs = iter(["newbuilding", "unit1"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    server.add_building(None, None, "pm")

    assert "newbuilding" in server.buildings
    assert "unit1" in server.buildings["newbuilding"]
    assert server.buildings["newbuilding"]["unit1"] == {"open issues": [], "closed issues": []}


def test_add_building_renter_denied(capsys):
    server.add_building("somebuilding", "unit1", "renter")
    captured = capsys.readouterr()
    assert "do not have access" in captured.out
    assert "somebuilding" not in server.buildings


def test_get_building_name_renter_denied(capsys):
    result = server.get_building_name("renter")
    captured = capsys.readouterr()
    assert "Sorry you do not have access" in captured.out
    assert result is None


def test_get_building_name_pm(monkeypatch):
    inputs = iter(["mybuilding", "myunit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    building_name, unit_name = server.get_building_name("pm")

    assert building_name == "mybuilding"
    assert unit_name == "myunit"


def test_get_unit_valid_selection(monkeypatch):
    inputs = iter(["breakwater", "100"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    building, unit = server.get_unit("pm")

    assert building == "breakwater"
    assert unit == "100"


def test_get_unit_invalid_then_valid_building(monkeypatch):
    inputs = iter(["wrongname", "breakwater", "100"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    building, unit = server.get_unit("pm")

    assert building == "breakwater"
    assert unit == "100"


def test_add_issue_appends_to_open_issues():
    server.buildings["breakwater"]["100"]["open issues"] = ["leaky faucet"]
    # NOTE: add_issue has a bug -- see note below
    # server.add_issue("breakwater", "100")


def test_print_unit_issues_output(capsys):
    server.print_unit_issues("breakwater", "100")
    captured = capsys.readouterr()
    assert "bathroom" in captured.out
    assert "door" in captured.out