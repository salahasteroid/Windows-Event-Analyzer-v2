"""The data the graphical interface draws, built from one finished analysis.

Everything returned here is plain JSON-safe data (dicts, lists, strings and
numbers) so it can cross from Python into the web interface unchanged.
"""

from collections import Counter

from modules.report_generator import group_for_report
from modules.time_range import parse_event_time


TIMELINE_BUCKETS = 24
MAX_CARDS = 60
MAX_SOLUTIONS = 8

LEVEL_KEYS = {
    "Critical": "critical",
    "Error": "error",
    "Warning": "warning",
}


def card_key(source, event_id):
    """Stable identity of a problem, used by "this is normal, hide it"."""

    return f"{str(source).casefold()}|{event_id}"


def _text(value):

    return "" if value is None else str(value)


def _online(lookup):

    lookup = lookup or {}

    return {
        "status": _text(lookup.get("status")),
        "title": _text(lookup.get("title")),
        "url": _text(lookup.get("url") or lookup.get("search_url")),
        "confidence": _text(lookup.get("confidence")),
        "summary": _text(lookup.get("summary")),
        "resolution": _text(lookup.get("resolution")),
    }


def _card(group):

    latest = group["latest"]
    analysis = latest.get("Analysis") or {}
    errors = analysis.get("error_codes") or []

    return {
        "key": card_key(latest.get("Source", ""), latest.get("EventID")),
        "event_id": latest.get("EventID"),
        "source": _text(latest.get("Source")),
        "channel": _text(latest.get("Channel")),
        "level": _text(latest.get("LevelName")),
        "count": group["count"],
        "first_time": group["first_time"],
        "last_time": group["last_time"],
        "name": _text(analysis.get("name")),
        "cause": _text(analysis.get("cause")),
        "known": bool(analysis.get("known")),
        "severity": analysis.get("severity") or 0,
        "severity_text": _text(analysis.get("severity_text")),
        "solutions": [
            _text(item) for item in (analysis.get("solutions") or [])
        ][:MAX_SOLUTIONS],
        "insights": [
            _text(item) for item in (analysis.get("insights") or [])
        ],
        "error_codes": [
            {
                "code": _text(item.get("code")),
                "description": _text(item.get("description")),
                "recommendation": _text(item.get("recommendation")),
            }
            for item in errors
        ],
        "reference": _text(analysis.get("reference")),
        "verified": _text(analysis.get("verified")),
        "message": _text(latest.get("Message"))[:600],
        "online": _online(analysis.get("online_lookup")),
    }


def _timeline(events, start_time, end_time):
    """Counts per time slice and level, for the events-over-time chart."""

    if start_time is None or end_time is None or end_time <= start_time:
        return {"start": "", "end": "", "buckets": []}

    span = (end_time - start_time).total_seconds()
    buckets = [
        {"critical": 0, "error": 0, "warning": 0}
        for _ in range(TIMELINE_BUCKETS)
    ]

    for event in events:

        moment = parse_event_time(event.get("Time", ""))
        key = LEVEL_KEYS.get(event.get("LevelName"))

        if moment is None or key is None:
            continue

        offset = (moment - start_time).total_seconds()

        if offset < 0 or offset > span:
            continue

        index = min(
            TIMELINE_BUCKETS - 1,
            int(offset / span * TIMELINE_BUCKETS),
        )
        buckets[index][key] += 1

    return {
        "start": start_time.isoformat(),
        "end": end_time.isoformat(),
        "buckets": buckets,
    }


def build_ui_payload(
    report_events,
    *,
    health_details,
    recommendations,
    findings,
    trends,
    security,
    reboots,
    start_time=None,
    end_time=None,
):
    """Everything the Results screen shows for one analysis."""

    groups = group_for_report(report_events)
    cards = [_card(group) for group in groups[:MAX_CARDS]]

    levels = Counter(event.get("LevelName") for event in report_events)
    severities = Counter(
        (event.get("Analysis") or {}).get("severity_text")
        for event in report_events
    )
    sources = Counter(
        _text(event.get("Source")) for event in report_events
    )

    return {
        "cards": cards,
        "problem_count": len(groups),
        "levels": {
            "critical": levels.get("Critical", 0),
            "error": levels.get("Error", 0),
            "warning": levels.get("Warning", 0),
        },
        "severities": {
            "critical": severities.get("CRITICAL", 0),
            "high": severities.get("HIGH", 0),
            "medium": severities.get("MEDIUM", 0),
            "low": severities.get("LOW", 0),
        },
        "timeline": _timeline(report_events, start_time, end_time),
        "top_sources": [
            {"source": name, "count": count}
            for name, count in sources.most_common(6)
        ],
        "deductions": [
            {
                "label": (
                    f"{item['source']} (Event {item['event_id']})"
                    f" x{item['count']}"
                ),
                "penalty": item["penalty"],
            }
            for item in health_details.get("events", [])[:6]
        ] + [
            {"label": item["title"], "penalty": item["penalty"]}
            for item in health_details.get("rules", [])
        ],
        "recommendations": [_text(item) for item in recommendations],
        "findings": [_text(item) for item in findings],
        "trends": (
            {
                "message": _text(trends.get("message")),
                "new": len(trends.get("new", [])),
                "increased": len(trends.get("increased", [])),
                "decreased": len(trends.get("decreased", [])),
                "resolved": len(trends.get("resolved", [])),
            }
            if trends else None
        ),
        "security": (
            {
                **security,
                "top_failed_accounts": [
                    list(item) for item in security["top_failed_accounts"]
                ],
                "top_failed_sources": [
                    list(item) for item in security["top_failed_sources"]
                ],
                "locked_accounts": [
                    list(item) for item in security["locked_accounts"]
                ],
            }
            if security else None
        ),
        "reboots": [
            {
                "time": _text(item.get("time")),
                "conclusion": _text(item.get("conclusion")),
                "confidence": _text(item.get("confidence")),
                "evidence": [_text(x) for x in item.get("evidence") or []],
                "advice": _text(item.get("advice")),
                "events": list(item.get("events") or []),
                "pattern": _text(item.get("pattern")),
            }
            for item in reboots
        ],
    }
