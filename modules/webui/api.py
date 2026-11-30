"""What the web interface can ask Python to do.

Every public method is callable from JavaScript (pywebview) and returns
plain JSON-safe data. State lives in underscore attributes so the bridge
never exposes it.
"""

import copy
import json
import os
import re
import subprocess
import sys
import threading
import traceback
import webbrowser
from collections import deque
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace

from modules import cli
from modules.database_loader import (
    clear_database_cache,
    load_event_database,
)
from modules.diagnostics import short_error, write_diagnostics
from modules.paths import (
    get_custom_database_dir,
    get_reports_dir,
    get_user_data_dir,
)
from modules.remote_check import check_remote_connection
from modules.update_check import check_for_update
from modules.version import __version__
from modules.webui import scheduler, store
from modules.webui.runner import parse_options, run_analysis


# (text printed by the analysis, stage, approximate percent)
_STAGES = (
    ("Collecting from", "collecting", 12),
    ("Logs:", "collecting", 12),
    ("Analyzing EVTX file", "collecting", 12),
    ("Searching Microsoft Learn", "searching", 45),
    ("Events Matching Selected Levels", "analyzing", 70),
    ("Correlation Analysis", "analyzing", 82),
    ("HTML report generated", "reporting", 94),
)

_REPORT_FILES = {
    "report": "event_report.html",
    "dashboard": "dashboard.html",
}


class _Output:
    """Receives everything the analysis prints and turns it into progress."""

    def __init__(self, api):
        self._api = api

    def write(self, text):
        if text:
            self._api._on_output(text)
        return len(text)

    def flush(self):
        pass


def is_admin():

    if sys.platform != "win32":
        return False

    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class Api:

    def __init__(self, analyze, initial_file=None):
        self._analyze = analyze
        self._initial_file = initial_file
        self._window = None
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._thread = None
        self._secrets = {}
        self._progress = self._fresh_progress("idle")
        self._result = None

    # -- helpers (not exposed) -------------------------------------------

    @staticmethod
    def _fresh_progress(state):
        return {
            "state": state,
            "stage": "",
            "percent": 0,
            "events_seen": 0,
            "log": [],
        }

    def _set_window(self, window):
        self._window = window

    def _on_output(self, text):

        with self._lock:

            progress = self._progress

            for line in text.splitlines():
                line = line.strip()
                if not line or set(line) == {"="}:
                    continue

                if line.startswith("Event ID"):
                    progress["events_seen"] += 1

                for marker, stage, percent in _STAGES:
                    if marker in line and percent >= progress["percent"]:
                        progress["stage"] = stage
                        progress["percent"] = percent

                progress["log"].append(line[:200])

            del progress["log"][:-40]

    def _reports_root(self):
        return get_reports_dir().resolve()

    def _inside_reports(self, path):

        try:
            Path(path).resolve().relative_to(self._reports_root())
        except (ValueError, OSError):
            return False

        return True

    @staticmethod
    def _open(path):

        path = str(path)

        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606 - a local file the app made
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        elif Path(path).is_dir():
            subprocess.Popen(["xdg-open", path])
        else:
            webbrowser.open(Path(path).resolve().as_uri())

    # -- state ------------------------------------------------------------

    def get_state(self):
        """Everything the interface needs when it opens."""

        settings = store.load_settings()
        runs = store.list_runs()

        latest_by_computer = {}
        for row in runs:
            latest_by_computer.setdefault(row["computer"], row)

        return {
            "version": __version__,
            "settings": settings,
            "is_admin": is_admin(),
            "platform": sys.platform,
            "history": runs,
            "computers": [
                {"address": address,
                 "last": latest_by_computer.get(address)}
                for address in settings["computers"]
            ],
            "local_last": latest_by_computer.get("local"),
            "running": self._progress["state"] == "running",
            "initial_file": self._initial_file,
        }

    def save_settings(self, patch):
        return store.update_settings(patch)

    def check_update(self):
        """{"current", "latest", "newer", "url"} or {"error": text}."""

        return check_for_update()

    # -- analysis ---------------------------------------------------------

    def start_analysis(self, raw):
        """Begin an analysis in the background. Poll get_progress()."""

        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return {"ok": False, "error": "An analysis is already running."}

        settings = store.load_settings()
        raw = dict(raw or {})
        raw["language"] = settings["language"]

        try:
            options = parse_options(raw)
        except ValueError as error:
            return {"ok": False, "error": str(error)}

        self._cancel = threading.Event()
        self._result = None
        self._progress = self._fresh_progress("running")
        os.environ["WEA_LANGUAGE"] = options["language"]

        self._thread = threading.Thread(
            target=self._work, args=(options, settings), daemon=True
        )
        self._thread.start()

        return {"ok": True}

    def _work(self, options, settings):

        output = _Output(self)

        try:
            with redirect_stdout(output), redirect_stderr(output):
                result = run_analysis(
                    options, self._analyze, self._cancel
                )
        except Exception as error:
            trace = traceback.format_exc()
            support = None
            try:
                support = str(write_diagnostics(
                    get_reports_dir(), trace,
                    {"Source": options["source"]},
                ))
            except OSError:
                pass
            self._result = {
                "state": "failed", "runs": [],
                "error": short_error(trace), "support_file": support,
            }
            self._progress["state"] = "error"
            return

        if result["state"] == "cancelled":
            self._progress["state"] = "cancelled"
            self._result = result
            return

        for run in result["runs"]:
            if run["summary"]:
                row = store.record_run(run["summary"], run["computer"])
                run["run_id"] = row["id"] if row else None

        result["alerts"] = self._send_alerts(result, settings)
        self._progress["percent"] = 100
        self._progress["state"] = "done"
        self._result = result

    def get_progress(self):

        with self._lock:
            progress = copy.deepcopy(self._progress)

        if progress["state"] in ("done", "error", "cancelled"):
            progress["result"] = self._result

        return progress

    def cancel(self):
        self._cancel.set()
        return {"ok": True}

    def pick_file(self):
        """Open the file chooser for a saved .evtx log."""

        if self._window is None:
            return None

        import webview

        chosen = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("Event logs (*.evtx)", "All files (*.*)"),
        )

        return str(chosen[0]) if chosen else None

    # -- alerts -----------------------------------------------------------

    def set_secret(self, name, value):
        """Keep a password for this session only; it is never saved."""

        if name == "smtp_password":
            self._secrets[name] = str(value or "")

        return {"ok": True}

    def _send_alerts(self, result, settings):
        """E-mail / webhook after a run, when configured. Never raises."""

        done = [r for r in result["runs"] if r["summary"]]
        failed = [r for r in result["runs"] if not r["summary"]]
        messages = []

        if not done:
            return messages

        worst = min(done, key=lambda r: r["summary"]["health_score"])
        email = settings["email"]

        if email["to"] and email["smtp"]:
            args = SimpleNamespace(
                smtp=email["smtp"],
                email_to=email["to"],
                email_from=email["from"],
                smtp_user=email["user"],
                smtp_password_env="WEA_GUI_SMTP_PASSWORD",
            )
            try:
                cli.send_email(
                    args,
                    "Windows Event Analyzer: lowest health score "
                    f"{worst['summary']['health_score']}",
                    "\n".join(
                        f"{r['computer']}: {r['summary']['health_score']}"
                        for r in done
                    ),
                    Path(worst["summary"]["report_dir"]) / "dashboard.html",
                    environ={
                        "WEA_GUI_SMTP_PASSWORD":
                            self._secrets.get("smtp_password", "")
                    },
                )
                messages.append({"kind": "email", "ok": True})
            except Exception as error:
                messages.append(
                    {"kind": "email", "ok": False, "error": str(error)}
                )

        if settings["webhook"]:
            try:
                cli.send_webhook(
                    settings["webhook"], cli.webhook_text(done, failed)
                )
                messages.append({"kind": "webhook", "ok": True})
            except Exception as error:
                messages.append(
                    {"kind": "webhook", "ok": False, "error": str(error)}
                )

        return messages

    # -- history ----------------------------------------------------------

    def get_run(self, run_id):
        return store.load_run(run_id)

    def compare_runs(self, first_id, second_id):
        return store.compare_runs(first_id, second_id)

    # -- computers --------------------------------------------------------

    def test_connection(self, raw):
        """Check one computer with the typed credentials."""

        raw = raw or {}
        ok, message = check_remote_connection({
            "computer": str(raw.get("computer") or "").strip(),
            "username": str(raw.get("username") or "").strip(),
            "password": str(raw.get("password") or ""),
            "domain": str(raw.get("domain") or "").strip(),
        })

        return {"ok": ok, "message": message}

    # -- own explanations -------------------------------------------------

    def _custom_database_path(self):

        folder = get_custom_database_dir() or (
            get_user_data_dir() / "database"
        )

        return folder / "event_definitions.json"

    def add_explanation(self, raw):
        """Save the user's own explanation for an Event ID."""

        raw = raw or {}
        event_id = str(raw.get("event_id", "")).strip()
        name = str(raw.get("name", "")).strip()
        cause = str(raw.get("cause", "")).strip()
        source = str(raw.get("source", "")).strip()
        steps = [
            s.strip() for s in str(raw.get("solutions", "")).splitlines()
            if s.strip()
        ]

        try:
            severity = int(raw.get("severity", 50))
        except (TypeError, ValueError):
            severity = -1

        if not event_id.isdigit():
            return {"ok": False, "error": "The Event ID must be a number."}
        if not name or not cause or not steps:
            return {"ok": False, "error": "Fill in the name, the cause and "
                                          "at least one step."}
        if not 0 <= severity <= 100:
            return {"ok": False, "error": "Severity is a number from 0 to 100."}

        entry = {
            "name": name,
            "cause": cause,
            "severity": severity,
            "solutions": steps,
        }
        if source:
            entry["sources"] = [source.casefold()]

        path = self._custom_database_path()

        try:
            existing = json.loads(path.read_text(encoding="utf-8")) \
                if path.exists() else {}
        except (OSError, ValueError):
            existing = {}

        # A custom entry replaces the built-in one for that Event ID, so
        # keep the built-in variants for other providers alongside it.
        previous = existing.get(event_id)
        if previous is None:
            previous = copy.deepcopy(load_event_database().get(event_id))

        kept = previous if isinstance(previous, list) else (
            [previous] if previous else []
        )
        kept = [
            item for item in kept
            if not (source and item.get("sources") == entry.get("sources"))
        ]
        existing[event_id] = [entry] + kept if kept else entry

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(existing, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        clear_database_cache()

        return {"ok": True, "path": str(path)}

    # -- scheduling -------------------------------------------------------

    def schedule_scan(self, raw):
        """Create the Task Scheduler job. Returns ok, message and command."""

        raw = dict(raw or {})
        email = store.load_settings()["email"]
        raw.setdefault("email_to", email["to"])
        raw.setdefault("smtp", email["smtp"])

        try:
            ok, message, command = scheduler.create_task(raw)
        except ValueError as error:
            return {"ok": False, "message": str(error), "command": ""}

        return {"ok": ok, "message": message, "command": command}

    # -- files and windows ------------------------------------------------

    def open_report(self, report_dir, which):
        """Open a report page or the reports folder."""

        if which == "folder":
            target = Path(report_dir or get_reports_dir())
        elif which in _REPORT_FILES:
            target = Path(report_dir) / _REPORT_FILES[which]
        elif which == "summary":
            target = Path(report_dir)
        else:
            return {"ok": False, "error": "Unknown report."}

        if not self._inside_reports(target) or not target.exists():
            return {"ok": False, "error": "That report is not available."}

        self._open(target)

        return {"ok": True}

    def open_link(self, url):
        """Open a Microsoft or GitHub page in the default browser."""

        from urllib.parse import urlsplit

        parts = urlsplit(str(url))
        host = (parts.hostname or "").lower()
        allowed = host.endswith(".microsoft.com") or host in (
            "microsoft.com", "github.com", "www.github.com"
        )

        if parts.scheme != "https" or not allowed:
            return {"ok": False, "error": "That address is not allowed."}

        webbrowser.open(str(url))

        return {"ok": True}

    def relaunch_as_admin(self):
        """Restart the app with administrator rights (Windows)."""

        if sys.platform != "win32":
            return {"ok": False, "error": "Only available on Windows."}

        try:
            import ctypes

            if getattr(sys, "frozen", False):
                parameters = ""
            else:
                parameters = f'"{Path(sys.argv[0]).resolve()}"'

            result = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, parameters, None, 1
            )
        except Exception as error:
            return {"ok": False, "error": str(error)}

        if result <= 32:
            return {"ok": False, "error": "Administrator approval was "
                                          "declined."}

        if self._window is not None:
            self._window.destroy()

        return {"ok": True}

    def support_info(self):
        """Where the app keeps its files, for the Settings screen."""

        return {
            "reports": str(get_reports_dir()),
            "data": str(get_user_data_dir()),
            "database": str(self._custom_database_path().parent),
        }
