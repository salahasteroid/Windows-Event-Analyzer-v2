"""Create a Windows Task Scheduler job that runs a scan unattended."""

import re
import subprocess
import sys
from pathlib import Path


TASK_NAME = "Windows Event Analyzer scan"


def _quote(value):
    return '"' + str(value).replace('"', "") + '"'


def build_scan_arguments(options):
    """Command-line arguments for the unattended scan (no passwords)."""

    arguments = ["--hours", str(int(options.get("hours", 24))), "--quiet"]
    logs = options.get("logs") or ["System"]
    arguments += ["--logs", ",".join(logs)]

    if options.get("email_to") and options.get("smtp"):
        arguments += ["--email-to", options["email_to"],
                      "--smtp", options["smtp"]]

    if options.get("fail_below"):
        arguments += ["--fail-below", str(int(options["fail_below"]))]

    return arguments


def build_command(options, executable=None):
    """The schtasks command as a list. Raises ValueError on bad input."""

    time_text = str(options.get("time", "07:00"))

    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time_text):
        raise ValueError("Enter the time as HH:MM, for example 07:00.")

    frequency = options.get("frequency", "DAILY")

    if frequency not in ("DAILY", "WEEKLY"):
        raise ValueError("Choose daily or weekly.")

    if executable is not None:
        run = _quote(executable)
    elif getattr(sys, "frozen", False):
        run = _quote(sys.executable)
    else:
        run = (
            f"{_quote(sys.executable)} "
            f"{_quote(Path(__file__).resolve().parents[2] / 'main.py')}"
        )

    task_run = run + " " + " ".join(build_scan_arguments(options))

    command = [
        "schtasks", "/Create", "/F",
        "/TN", TASK_NAME,
        "/TR", task_run,
        "/SC", frequency,
        "/ST", time_text,
    ]

    if frequency == "WEEKLY":
        command += ["/D", "MON"]

    return command


def create_task(options, executable=None, runner=subprocess.run,
                platform_name=None):
    """Create the job. Returns (ok, message, command_text)."""

    command = build_command(options, executable)
    text = subprocess.list2cmdline(command)

    if (platform_name or sys.platform) != "win32":
        return False, "Task Scheduler is only available on Windows.", text

    try:
        done = runner(command, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        return False, f"Could not run schtasks: {error}", text

    if done.returncode != 0:
        detail = (done.stderr or done.stdout or "").strip()
        return False, detail or "schtasks failed.", text

    return True, "The scan is scheduled.", text
