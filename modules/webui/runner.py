"""Runs one analysis for the graphical interface.

The analysis itself is the same function the command line uses; this module
only turns the screen's choices into its arguments and, for other PCs,
collects from several computers at once.
"""

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

from modules.event_channels import SUPPORTED_LOGS
from modules.event_levels import DEFAULT_EVENT_LEVELS
from modules.paths import get_reports_dir
from modules.remote_summary import generate_remote_summary
from modules.remote_targets import (
    MAX_PARALLEL_REMOTE_TARGETS,
    parse_remote_targets,
    remote_report_dir,
)


SOURCES = ("local", "file", "remote")


def _local_time(text, label):

    try:
        return datetime.fromisoformat(str(text)).astimezone()
    except ValueError as error:
        raise ValueError(f"Enter a valid {label} date and time.") from error


def parse_options(raw, now=None):
    """Validated analysis options. Raises ValueError with a plain message."""

    raw = raw or {}
    source = raw.get("source", "local")

    if source not in SOURCES:
        raise ValueError("Choose what to analyze.")

    logs = [x for x in (raw.get("logs") or ["System"]) if x in SUPPORTED_LOGS]
    if not logs:
        raise ValueError("Turn on at least one log (System, Application or "
                         "Security).")

    levels = tuple(
        sorted({int(x) for x in (raw.get("levels") or DEFAULT_EVENT_LEVELS)
                if int(x) in (1, 2, 3, 4)})
    )
    if not levels:
        raise ValueError("Select at least one event level.")

    end = now or datetime.now(timezone.utc)

    if raw.get("start") and raw.get("end"):
        start = _local_time(raw["start"], "start")
        end = _local_time(raw["end"], "end")
        if start > end:
            raise ValueError("The start time must be before the end time.")
    else:
        try:
            hours = float(raw.get("hours", 24))
        except (TypeError, ValueError) as error:
            raise ValueError("Choose a time range.") from error
        if not 0 < hours <= 720:
            raise ValueError("Choose a time range between 1 hour and 30 days.")
        start = end - timedelta(hours=hours)

    options = {
        "source": source,
        "logs": logs,
        "levels": levels,
        "start": start,
        "end": end,
        "language": "ar" if raw.get("language") == "ar" else "en",
        "file": None,
        "computers": [],
        "username": "",
        "password": "",
        "domain": "",
    }

    if source == "file":
        path = Path(str(raw.get("file") or ""))
        if not path.is_file():
            raise ValueError("Choose an existing .evtx file.")
        options["file"] = str(path)

    if source == "remote":
        options["computers"] = parse_remote_targets(
            " ".join(str(x) for x in raw.get("computers") or [])
        )
        if not options["computers"]:
            raise ValueError("Add at least one computer address.")
        options["username"] = str(raw.get("username") or "").strip()
        options["password"] = str(raw.get("password") or "")
        options["domain"] = str(raw.get("domain") or "").strip()
        if not options["username"] or not options["password"]:
            raise ValueError("Enter the username and password for the "
                             "other computers.")

    return options


def _collect(target, options, cancel_event, reader):

    events = []

    for log_name in options["logs"]:
        kwargs = {} if log_name == "System" else {"log_name": log_name}
        events.extend(reader(
            start_time=options["start"],
            end_time=options["end"],
            levels=options["levels"],
            remote_options={
                "computer": target,
                "username": options["username"],
                "password": options["password"],
                "domain": options["domain"],
            },
            cancellation_event=cancel_event,
            **kwargs,
        ))

    return events


def run_analysis(options, analyze, cancel_event, on_level=None,
                 reader=None, reports_root=None):
    """Returns {"state", "runs": [{computer, summary, error}], "summary_page"}.

    state is success, partial, failed or cancelled.
    """

    common = dict(
        start_time=options["start"],
        end_time=options["end"],
        selected_levels=options["levels"],
        cancellation_event=cancel_event,
        result_level_callback=on_level,
        logs=options["logs"],
        language=options["language"],
    )
    runs = []

    if options["source"] != "remote":

        summary = analyze(
            evtx_file=options["file"],
            **common,
        )

        if cancel_event.is_set() or summary is None:
            return {"state": "cancelled", "runs": [], "summary_page": None}

        return {
            "state": "success",
            "runs": [{
                "computer": summary.get("computer", "local"),
                "summary": summary,
                "error": None,
            }],
            "summary_page": None,
        }

    if reader is None:
        from modules.event_reader import get_recent_events as reader

    targets = options["computers"]
    collected = {}
    failures = {}
    workers = min(MAX_PARALLEL_REMOTE_TARGETS, len(targets))

    print(f"Collecting from {len(targets)} computer(s)...")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_collect, target, options, cancel_event, reader):
            target for target in targets
        }
        for future in as_completed(futures):
            target = futures[future]
            try:
                collected[target] = future.result()
                print(f"Collected {len(collected[target])} event(s) "
                      f"from {target}.")
            except Exception as error:
                failures[target] = str(error)
                print(f"Collection failed for {target}: {error}")

    if cancel_event.is_set():
        return {"state": "cancelled", "runs": [], "summary_page": None}

    root = Path(reports_root) if reports_root else get_reports_dir()

    for target in targets:

        if target in failures:
            runs.append({"computer": target, "summary": None,
                         "error": failures[target]})
            continue

        if cancel_event.is_set():
            return {"state": "cancelled", "runs": [], "summary_page": None}

        print(f"Analyzing {target}...")

        try:
            summary = analyze(
                evtx_file=None,
                remote_options={
                    "computer": target,
                    "username": options["username"],
                    "password": options["password"],
                    "domain": options["domain"],
                },
                collected_events=collected[target],
                output_dir=remote_report_dir(root, target),
                **common,
            )
            runs.append({"computer": target, "summary": summary,
                         "error": None if summary else "no result"})
        except Exception as error:
            runs.append({"computer": target, "summary": None,
                         "error": str(error)})

    done = [r for r in runs if r["summary"]]
    page = None

    if done and len(targets) > 1:
        try:
            page = str(generate_remote_summary(runs, root / "remote"))
        except OSError:
            page = None

    if not done:
        state = "failed"
    elif len(done) < len(runs):
        state = "partial"
    else:
        state = "success"

    return {"state": state, "runs": runs, "summary_page": page}
