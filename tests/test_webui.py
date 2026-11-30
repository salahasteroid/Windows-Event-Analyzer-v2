import json
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

import main
from modules import ui_payload
from modules.webui import api as api_module
from modules.webui import runner, scheduler, store
from modules.webui.api import Api

ASSETS = Path(__file__).resolve().parent.parent / "modules" / "webui" / "assets"


def _event(event_id=41, source="Microsoft-Windows-Kernel-Power", level=1,
           when=None, channel="System"):
    when = when or datetime.now(timezone.utc) - timedelta(hours=1)
    return {
        "EventID": event_id, "Source": source, "Level": level,
        "Time": when.isoformat(), "Computer": "PC", "Channel": channel,
        "Message": "m", "Data": [],
    }


@pytest.fixture
def summary(tmp_path):
    events = [_event(), _event(), _event(10016, "DCOM", 3)]
    with patch.object(main, "lookup_events", return_value={}):
        return main.main(collected_events=events, output_dir=tmp_path / "r",
                         selected_levels=(1, 2, 3))


def test_summary_carries_ui_payload(summary):
    ui = summary["ui"]
    json.dumps(summary)  # must cross the bridge as plain JSON
    assert ui["problem_count"] == 2
    assert ui["cards"][0]["event_id"] == 41
    assert ui["cards"][0]["count"] == 2
    assert sum(b["critical"] for b in ui["timeline"]["buckets"]) == 2
    assert ui["cards"][0]["key"] == ui_payload.card_key(
        "Microsoft-Windows-Kernel-Power", 41)


def test_settings_are_validated_and_saved():
    saved = store.update_settings(
        {"language": "ar", "theme": "bogus", "hours": 99999, "logs": ["x"],
         "email": {"smtp": " s ", "evil": "x"}, "unknown": 1})
    assert saved["language"] == "ar"
    assert saved["theme"] == "system"
    assert saved["hours"] == 720
    assert saved["logs"] == ["System", "Application"]
    assert saved["email"]["smtp"] == "s" and "evil" not in saved["email"]
    assert "unknown" not in saved
    assert store.load_settings()["language"] == "ar"


def test_history_records_opens_and_compares(summary):
    first = store.record_run(summary, "local")
    changed = json.loads(json.dumps(summary))
    changed["health_score"] = summary["health_score"] + 10
    changed["ui"]["cards"] = changed["ui"]["cards"][:1]
    second = store.record_run(changed, "local")
    assert [r["id"] for r in store.list_runs()] == [second["id"], first["id"]]
    assert store.load_run(first["id"])["health_score"] == summary["health_score"]
    assert store.load_run("../../etc/passwd") is None
    diff = store.compare_runs(first["id"], second["id"])
    assert diff["score_change"] == 10
    assert len(diff["resolved"]) == 1


def test_history_is_capped():
    fake = {"ui": {"problem_count": 0, "cards": []}, "health_score": 90,
            "event_count": 0}
    for _ in range(store.MAX_RUNS + 3):
        store.record_run(fake, "local")
    assert len(store.list_runs()) == store.MAX_RUNS


def test_parse_options_validation(tmp_path):
    with pytest.raises(ValueError):
        runner.parse_options({"source": "nope"})
    with pytest.raises(ValueError):
        runner.parse_options({"logs": ["Bogus"]})
    with pytest.raises(ValueError):
        runner.parse_options({"source": "file", "file": str(tmp_path / "x")})
    with pytest.raises(ValueError):
        runner.parse_options({"source": "remote", "computers": ["1.2.3.4"]})
    with pytest.raises(ValueError):
        runner.parse_options({"source": "remote", "computers": ["bad host"],
                              "username": "u", "password": "p"})
    options = runner.parse_options({"hours": 6, "language": "ar"})
    assert (options["end"] - options["start"]) == timedelta(hours=6)
    assert options["language"] == "ar"
    remote = runner.parse_options(
        {"source": "remote", "computers": ["10.0.0.5", "10.0.0.5"],
         "username": "u", "password": "p"})
    assert remote["computers"] == ["10.0.0.5"]


def test_remote_run_collects_each_computer(tmp_path):
    options = runner.parse_options(
        {"source": "remote", "computers": ["10.0.0.5", "10.0.0.6"],
         "username": "u", "password": "p", "logs": ["System", "Security"]})
    calls = []

    def reader(**kw):
        calls.append((kw["remote_options"]["computer"], kw.get("log_name")))
        if kw["remote_options"]["computer"] == "10.0.0.6":
            raise OSError("unreachable")
        return [{"EventID": 1}]

    def analyze(**kw):
        return {"computer": kw["remote_options"]["computer"],
                "health_score": 90, "event_count": 1, "critical": 0,
                "high": 0, "report_dir": str(kw["output_dir"]), "ui": {}}

    with patch.object(runner, "generate_remote_summary", return_value="p"):
        result = runner.run_analysis(options, analyze, threading.Event(),
                                     reader=reader, reports_root=tmp_path)
    assert result["state"] == "partial"
    assert ("10.0.0.5", None) in calls and ("10.0.0.5", "Security") in calls
    assert [r["error"] is None for r in result["runs"]] == [True, False]


def test_api_runs_analysis_and_reports_progress(tmp_path):
    def analyze(**kw):
        print("Logs: System")
        print("Searching Microsoft Learn for event explanations...")
        print("Event ID : 41")
        return {"computer": "local", "health_score": 77, "event_count": 1,
                "critical": 1, "high": 0, "logs": ["System"],
                "report_dir": str(tmp_path), "ui": {"problem_count": 1,
                                                    "cards": []}}

    api = Api(analyze)
    assert api.start_analysis({"hours": 1})["ok"]
    api._thread.join(5)
    progress = api.get_progress()
    assert progress["state"] == "done" and progress["percent"] == 100
    assert progress["events_seen"] == 1
    assert progress["result"]["runs"][0]["summary"]["health_score"] == 77
    assert api.get_state()["history"][0]["health_score"] == 77


def test_api_rejects_bad_input_and_double_start():
    api = Api(lambda **kw: None)
    assert not api.start_analysis({"source": "file"})["ok"]
    gate = threading.Event()
    slow = Api(lambda **kw: gate.wait(5))
    assert slow.start_analysis({})["ok"]
    assert not slow.start_analysis({})["ok"]
    slow.cancel()
    gate.set()
    slow._thread.join(5)


def test_api_failure_writes_support_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def boom(**kw):
        raise ValueError("kaboom")

    api = Api(boom)
    api.start_analysis({})
    api._thread.join(5)
    progress = api.get_progress()
    assert progress["state"] == "error"
    assert "kaboom" in progress["result"]["error"]
    assert Path(progress["result"]["support_file"]).exists()


def test_open_report_refuses_paths_outside_reports(tmp_path):
    api = Api(lambda **kw: None)
    assert not api.open_report(str(tmp_path), "folder")["ok"]
    assert not api.open_report("../..", "dashboard")["ok"]
    assert not api.open_report("x", "other")["ok"]


def test_open_link_allows_only_microsoft_and_github():
    api = Api(lambda **kw: None)
    with patch.object(api_module.webbrowser, "open") as opened:
        assert api.open_link("https://learn.microsoft.com/x")["ok"]
        assert not api.open_link("http://learn.microsoft.com/x")["ok"]
        assert not api.open_link("https://evil.example/microsoft.com")["ok"]
        assert not api.open_link("https://learn.microsoft.com.evil.io/")["ok"]
        assert opened.call_count == 1


def test_add_explanation_keeps_other_provider_variants(monkeypatch, tmp_path):
    monkeypatch.setenv("WINDOWS_EVENT_ANALYZER_DATABASE_DIR", str(tmp_path))
    api = Api(lambda **kw: None)
    bad = api.add_explanation({"event_id": "x", "name": "n", "cause": "c",
                               "solutions": "s"})
    assert not bad["ok"]
    ok = api.add_explanation({"event_id": "7034", "source": "My Service",
                              "name": "Mine", "cause": "Because",
                              "solutions": "One\nTwo", "severity": 40})
    assert ok["ok"]
    from modules.event_catalog import find_event_definition
    mine = find_event_definition(7034, "My Service")
    assert mine["name"] == "Mine" and mine["solutions"] == ["One", "Two"]
    other = find_event_definition(7034, "Service Control Manager")
    assert other is not None and other["name"] != "Mine"


def test_schedule_command_is_safe_and_validated():
    with pytest.raises(ValueError):
        scheduler.build_command({"time": "25:99"})
    command = scheduler.build_command(
        {"time": "07:30", "hours": 24, "logs": ["System"]}, "C:/a b/app.exe")
    text = " ".join(command)
    assert "07:30" in text and "--quiet" in text and "password" not in text.lower()
    ok, message, shown = scheduler.create_task(
        {"time": "07:30"}, "app.exe", platform_name="linux")
    assert not ok and "Windows" in message and "schtasks" in shown
    calls = []

    class Done:
        returncode = 0
        stdout = stderr = ""

    ok, _, _ = scheduler.create_task(
        {"time": "07:30"}, "app.exe", runner=lambda c, **k: calls.append(c) or Done(),
        platform_name="win32")
    assert ok and calls[0][0] == "schtasks"


def test_every_ui_text_key_exists_in_both_languages():
    source = (ASSETS / "i18n.js").read_text(encoding="utf-8")
    english = source[source.index("en: {"):source.index("ar: {")]
    arabic = source[source.index("ar: {"):]
    en_keys = set(re.findall(r"\b([a-z][a-z0-9_]*): '", english))
    ar_keys = set(re.findall(r"\b([a-z][a-z0-9_]*): '", arabic))
    assert en_keys == ar_keys
    used = set()
    for name in ("ui.js", "home.js", "results.js", "other.js", "app.js"):
        used |= set(re.findall(r"\bt\('([a-z0-9_]+)'", (ASSETS / name).read_text(encoding="utf-8")))
    used |= {"conf_high", "conf_medium", "conf_low", "sev_critical", "sev_high",
             "sev_medium", "sev_low"}
    used = {k for k in used if not k.endswith("_")}
    assert used <= en_keys, sorted(used - en_keys)
    for name in ("ui.js", "home.js", "results.js", "other.js"):
        text = (ASSETS / name).read_text(encoding="utf-8")
        for pair in re.findall(r"\['[a-z]+', '([a-z_0-9]+)'", text):
            if pair.split("_")[0] in ("lvl", "log", "time", "theme", "f", "col", "cmp", "sec", "stage"):
                assert pair in en_keys, pair


def test_interface_has_no_external_resources_and_no_inner_html_of_data():
    for path in ASSETS.glob("*"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(src|href)=\"https?://", text), path.name
        if path.name != "icons.js":
            assert ".innerHTML" not in text, path.name


def test_assets_are_listed_in_the_build_spec():
    spec = (Path(__file__).resolve().parent.parent
            / "WindowsEventAnalyzer.spec").read_text(encoding="utf-8")
    assert "webui" in spec and "assets" in spec
