import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from modules import cli
from modules.analyzer import analyze_event
from modules.i18n import normalize_language, STRINGS
from modules.report_generator import generate_html_report

OFFLINE = {"status": "skipped"}


def make_event(event_id, source, level=1, name="Critical"):
    event = {"EventID": event_id, "Source": source, "Level": level,
             "LevelName": name, "Time": "2026-11-27T09:00:00Z",
             "Computer": "PC1", "Channel": "System", "Data": [], "Message": ""}
    event["Analysis"] = analyze_event(event, online_lookup=OFFLINE)
    return event


def render(events, tmp_path, **kwargs):
    generate_html_report(events, output_dir=tmp_path, **kwargs)
    return (tmp_path / "event_report.html").read_text(encoding="utf-8")


def test_arabic_report_is_rtl_with_arabic_advice(tmp_path):
    html = render([make_event(41, "Microsoft-Windows-Kernel-Power")],
                  tmp_path, language="ar")
    assert 'lang="ar" dir="rtl"' in html
    assert "إعادة تشغيل غير متوقعة" in html
    assert "ماذا تفعل" in html and "BugcheckCode" in html
    assert "Start here" not in html and "ابدأ من هنا" in html


def test_event_without_arabic_text_falls_back_to_english(tmp_path):
    html = render([make_event(7, "disk", 2, "Error")], tmp_path, language="ar")
    assert "Disk Error" in html                      # English fallback
    assert "(الشرح بالإنجليزية)" in html              # says so


def test_english_is_the_default_and_env_var_selects_language(tmp_path, monkeypatch):
    event = make_event(41, "Microsoft-Windows-Kernel-Power")
    assert 'dir="ltr"' in render([event], tmp_path)
    monkeypatch.setenv("WEA_LANGUAGE", "ar")
    assert 'dir="rtl"' in render([event], tmp_path)
    assert 'dir="ltr"' in render([event], tmp_path, language="en")


def test_language_values_and_string_tables_match():
    assert normalize_language("AR") == "ar" and normalize_language("fr") == "en"
    assert set(STRINGS["en"]) == set(STRINGS["ar"])


def test_language_does_not_leak_between_reports(tmp_path):
    event = make_event(41, "Microsoft-Windows-Kernel-Power")
    render([event], tmp_path, language="ar")
    assert 'dir="ltr"' in render([event], tmp_path)


def test_every_arabic_definition_is_complete():
    path = Path(__file__).resolve().parent.parent / "database" / "event_definitions.json"
    data = json.loads(path.read_text("utf-8"))
    found = 0
    for entry in data.values():
        for item in entry if isinstance(entry, list) else [entry]:
            if "name_ar" in item:
                found += 1
                assert item["cause_ar"] and item["solutions_ar"]
    assert found >= 11


# ---- CLI language + webhook
def summary(score, tmp_path):
    return {"computer": "local", "health_score": score, "event_count": 1,
            "critical": 1, "high": 0, "findings": [], "report_dir": str(tmp_path)}


def test_cli_passes_language(tmp_path):
    seen = {}

    def analyze(**kwargs):
        seen.update(kwargs)
        return summary(90, tmp_path)

    cli.run_cli(["--language", "ar", "--output-dir", str(tmp_path)], analyze)
    assert seen["language"] == "ar"
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--language", "fr"])


class Hook(BaseHTTPRequestHandler):
    received = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        Hook.received.append((self.headers["Content-Type"], json.loads(body)))
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


def test_webhook_posts_summary_to_local_server(tmp_path):
    server = HTTPServer(("127.0.0.1", 0), Hook)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    Hook.received.clear()

    code = cli.run_cli(
        ["--webhook", f"http://127.0.0.1:{server.server_port}/hook",
         "--fail-below", "95", "--output-dir", str(tmp_path)],
        lambda **kw: summary(80, tmp_path))
    server.shutdown()

    assert code == 1
    content_type, body = Hook.received[0]
    assert content_type == "application/json"
    assert "score 80" in body["text"] and "below threshold" in body["text"]


def test_webhook_requires_https_for_remote_addresses():
    with pytest.raises(ValueError):
        cli.send_webhook("http://example.com/hook", "x")
    with pytest.raises(ValueError):
        cli.send_webhook("ftp://localhost/hook", "x")


def test_webhook_failure_is_reported_not_fatal(tmp_path, capsys):
    def broken(request, timeout=None):
        raise OSError("no route")

    code = cli.run_cli(
        ["--webhook", "https://hooks.example.com/x", "--output-dir", str(tmp_path)],
        lambda **kw: summary(90, tmp_path), webhook_opener=broken)
    assert code == 0
    assert "Webhook failed: no route" in capsys.readouterr().out


def test_webhook_text_lists_failed_computers_last():
    text = cli.webhook_text(
        [{"computer": "a", "summary": {"health_score": 70, "critical": 2, "high": 1}}],
        [{"computer": "b", "error": "offline"}])
    assert text.splitlines()[-1] == "b: NOT analyzed (offline)"
