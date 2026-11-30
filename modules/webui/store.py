"""Settings and run history of the graphical interface.

Both live in %LOCALAPPDATA%\\WindowsEventAnalyzer. Passwords are never
written here.
"""

import json
import re
from datetime import datetime, timezone

from modules.paths import get_user_data_dir


MAX_RUNS = 30
SETTINGS_FILE = "ui_settings.json"
HISTORY_DIR = "history"
INDEX_FILE = "index.json"

DEFAULT_SETTINGS = {
    "language": "en",
    "theme": "system",
    "first_run_done": False,
    "hidden": [],
    "computers": [],
    "username": "",
    "domain": "",
    "email": {"smtp": "", "from": "", "to": "", "user": ""},
    "webhook": "",
    "hours": 24,
    "logs": ["System", "Application"],
    "levels": [1, 2, 3],
}

_EMAIL_KEYS = ("smtp", "from", "to", "user")


def _atomic_write(path, data):

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    temporary.replace(path)


def _read(path, default):

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _settings_path():
    return get_user_data_dir() / SETTINGS_FILE


def clean_settings(raw):
    """Valid settings only; anything unknown or malformed is dropped."""

    result = json.loads(json.dumps(DEFAULT_SETTINGS))

    if not isinstance(raw, dict):
        return result

    if raw.get("language") in ("en", "ar"):
        result["language"] = raw["language"]

    if raw.get("theme") in ("system", "light", "dark"):
        result["theme"] = raw["theme"]

    if isinstance(raw.get("first_run_done"), bool):
        result["first_run_done"] = raw["first_run_done"]

    for key in ("hidden", "computers"):
        value = raw.get(key)
        if isinstance(value, list):
            result[key] = [str(item) for item in value][:200]

    for key in ("username", "domain", "webhook"):
        if isinstance(raw.get(key), str):
            result[key] = raw[key].strip()

    email = raw.get("email")
    if isinstance(email, dict):
        result["email"] = {
            key: str(email.get(key, "")).strip() for key in _EMAIL_KEYS
        }

    hours = raw.get("hours")
    if isinstance(hours, (int, float)) and not isinstance(hours, bool):
        result["hours"] = max(1, min(720, hours))

    logs = raw.get("logs")
    if isinstance(logs, list):
        kept = [x for x in logs if x in ("System", "Application", "Security")]
        if kept:
            result["logs"] = kept

    levels = raw.get("levels")
    if isinstance(levels, list):
        kept = [x for x in levels if x in (1, 2, 3, 4)]
        if kept:
            result["levels"] = kept

    return result


def load_settings():
    return clean_settings(_read(_settings_path(), {}))


def update_settings(patch):
    """Merge a partial change, save and return the full settings."""

    merged = {**load_settings(), **(patch if isinstance(patch, dict) else {})}
    settings = clean_settings(merged)
    _atomic_write(_settings_path(), settings)
    return settings


def _history_dir():
    return get_user_data_dir() / HISTORY_DIR


def list_runs():
    """Saved runs, newest first (summary rows only)."""

    index = _read(_history_dir() / INDEX_FILE, [])

    return index if isinstance(index, list) else []


def record_run(summary, computer=None):
    """Keep one finished analysis. Returns its row, or None."""

    if not isinstance(summary, dict) or "ui" not in summary:
        return None

    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%d-%H%M%S-%f")
    ui = summary["ui"]

    row = {
        "id": run_id,
        "time": now.isoformat(timespec="seconds"),
        "computer": computer or summary.get("computer", "local"),
        "health_score": summary.get("health_score", 0),
        "event_count": summary.get("event_count", 0),
        "critical": summary.get("critical", 0),
        "high": summary.get("high", 0),
        "problems": ui.get("problem_count", 0),
        "logs": summary.get("logs", []),
        "report_dir": summary.get("report_dir", ""),
    }

    folder = _history_dir()
    _atomic_write(folder / f"{run_id}.json", {"row": row, "summary": summary})

    runs = [row] + list_runs()
    for old in runs[MAX_RUNS:]:
        (folder / f"{old['id']}.json").unlink(missing_ok=True)
    _atomic_write(folder / INDEX_FILE, runs[:MAX_RUNS])

    return row


def load_run(run_id):
    """The stored summary of a run, or None."""

    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9]{6}", str(run_id)):
        return None

    data = _read(_history_dir() / f"{run_id}.json", None)

    return data.get("summary") if isinstance(data, dict) else None


def compare_runs(first_id, second_id):
    """What changed from the older run to the newer one."""

    first, second = load_run(first_id), load_run(second_id)

    if first is None or second is None:
        return None

    def cards(summary):
        return {c["key"]: c for c in summary["ui"]["cards"]}

    older, newer = cards(first), cards(second)

    def brief(card):
        return {
            "key": card["key"],
            "event_id": card["event_id"],
            "source": card["source"],
            "name": card["name"],
            "count": card["count"],
        }

    return {
        "score_change": second["health_score"] - first["health_score"],
        "events_change": second["event_count"] - first["event_count"],
        "new": [brief(newer[k]) for k in newer if k not in older],
        "resolved": [brief(older[k]) for k in older if k not in newer],
        "worse": [
            brief(newer[k]) for k in newer
            if k in older and newer[k]["count"] > older[k]["count"]
        ],
        "better": [
            brief(newer[k]) for k in newer
            if k in older and newer[k]["count"] < older[k]["count"]
        ],
    }
