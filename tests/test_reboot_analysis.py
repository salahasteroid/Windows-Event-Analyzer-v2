import json
from pathlib import Path

from modules.reboot_analysis import analyze_reboots


def ev(event_id, minute, source="Microsoft-Windows-Kernel-Power", day=1, **data):
    return {"EventID": event_id, "Source": source,
            "Time": f"2026-11-{day:02d}T10:{minute:02d}:00Z",
            "Data": [{"name": k, "value": str(v)} for k, v in data.items()]}


def test_blue_screen_from_event_41_code():
    result = analyze_reboots([
        ev(41, 5, BugcheckCode=10, PowerButtonTimestamp=0),
        ev(6008, 5, "EventLog")])
    assert len(result) == 1
    assert result[0]["conclusion"].startswith("Blue screen (0x0000000a)")
    assert result[0]["confidence"] == "high"
    assert "IRQL_NOT_LESS_OR_EQUAL" in " ".join(result[0]["evidence"])


def test_blue_screen_from_event_1001_only():
    result = analyze_reboots([
        ev(41, 5, BugcheckCode=0, PowerButtonTimestamp=0),
        ev(1001, 6, "Microsoft-Windows-WER-SystemErrorReporting")])
    assert result[0]["conclusion"].startswith("Blue screen")


def test_power_button_forced_off():
    result = analyze_reboots([ev(41, 5, BugcheckCode=0, PowerButtonTimestamp=555)])
    assert result[0]["conclusion"].startswith("Power forced off")


def test_planned_restart_is_not_a_fault():
    result = analyze_reboots([
        ev(1074, 0, "User32"),
        ev(6008, 4, "EventLog")])
    assert result[0]["conclusion"] == "Planned restart"


def test_no_evidence_means_power_or_hang_with_medium_confidence():
    result = analyze_reboots([ev(41, 5, BugcheckCode=0, PowerButtonTimestamp=0)])
    assert result[0]["conclusion"].startswith("Power loss or hard hang")
    assert result[0]["confidence"] == "medium"


def test_separate_restarts_and_pattern_note_newest_first():
    events = []
    for day in (1, 2, 3):
        events.append(ev(41, 5, day=day, BugcheckCode=0, PowerButtonTimestamp=0))
    result = analyze_reboots(events)
    assert [r["time"][8:10] for r in result] == ["03", "02", "01"]
    assert "3 unexpected restarts" in result[0]["pattern"]


def test_events_without_a_restart_give_nothing():
    assert analyze_reboots([ev(7000, 1, "Service Control Manager")]) == []
    assert analyze_reboots([{"EventID": 41, "Time": "bad"}]) == []


def test_every_verified_definition_has_an_official_link_and_date():
    path = Path(__file__).resolve().parent.parent / "database" / "event_definitions.json"
    data = json.loads(path.read_text("utf-8"))
    found = 0
    for entry in data.values():
        for item in entry if isinstance(entry, list) else [entry]:
            if "reference" in item:
                found += 1
                assert item["reference"].startswith("https://learn.microsoft.com/")
                assert item["verified"].startswith("2026-")
    assert found >= 10


def test_dashboard_shows_restart_conclusions(tmp_path):
    from modules.dashboard_generator import generate_dashboard

    reboots = analyze_reboots([ev(41, 5, BugcheckCode=0, PowerButtonTimestamp=0)])
    generate_dashboard([], 90, [], [], output_dir=tmp_path, reboots=reboots)
    html = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert "Why did it restart?" in html and "Power loss or hard hang" in html

    generate_dashboard([], 90, [], [], output_dir=tmp_path)
    assert "Why did it restart?" not in (tmp_path / "dashboard.html").read_text("utf-8")
