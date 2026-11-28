"""Why did the computer restart? One conclusion per restart.

Windows records a restart as several separate events (41, 6008, 1001, 1074,
6005...). This groups the ones that belong to the same restart and says
what the evidence points to, with the confidence that evidence deserves.
"""

from datetime import timedelta

from modules.database_loader import load_error_code_database, normalize_error_code
from modules.insights import _field
from modules.time_range import parse_event_time

WINDOW = timedelta(minutes=10)
ANCHORS = {41, 6008}


def _is(event, event_id, source_part=None):

    if event.get("EventID") != event_id:
        return False

    return (
        source_part is None
        or source_part in str(event.get("Source", "")).casefold()
    )


def _stop_code(group):
    """A non-zero blue-screen code from Event 41, or None."""

    for event in group:
        if _is(event, 41):
            raw = _field(event, "BugcheckCode")
            if raw and raw.isdigit() and int(raw) != 0:
                return normalize_error_code(f"0x{int(raw):x}")

    return None


def _classify(group, planned_nearby):

    evidence = []
    stop = _stop_code(group)
    crash_event = any(_is(e, 1001, "wer-systemerrorreporting") for e in group)
    forced = any(
        _is(e, 41) and (_field(e, "PowerButtonTimestamp") or "0").isdigit()
        and int(_field(e, "PowerButtonTimestamp") or 0) > 0
        for e in group
    )

    if stop or crash_event:
        info = load_error_code_database().get(stop) if stop else None
        label = f"Blue screen{f' ({stop})' if stop else ''}"

        if info:
            evidence.append(f"Stop code {stop}: {info['description']}.")
            advice = info["recommendation"]
        else:
            advice = (
                "Find the stop code in the crash dump or in Event 1001, then "
                "look it up in Microsoft's bug check reference."
            )

        evidence.append(
            "Event 1001 (crash report) was recorded."
            if crash_event else "Event 41 carries a non-zero BugcheckCode."
        )

        return label, "high", evidence, advice

    if forced:
        return (
            "Power forced off with the power button",
            "high",
            ["Event 41 has a PowerButtonTimestamp, so the button was held."],
            "Find why the PC froze: check Event 41/1001 history, drivers, "
            "temperatures and memory.",
        )

    if planned_nearby:
        return (
            "Planned restart",
            "high",
            ["Event 1074 shows a user or program requested the restart."],
            "No fault. If it was not expected, check which program or "
            "user in Event 1074 asked for it (Windows Update, installer...).",
        )

    return (
        "Power loss or hard hang (no software cause recorded)",
        "medium",
        ["No stop code, no crash report and no power-button press."],
        "Check the power supply, UPS/mains and cables first, then "
        "temperatures and RAM. Software rarely leaves no trace.",
    )


def analyze_reboots(events):
    """Incidents newest first: {"time", "conclusion", "confidence",
    "evidence", "advice", "events"}."""

    stamped = []

    for event in events:
        moment = parse_event_time(event.get("Time", ""))
        if moment is not None:
            stamped.append((moment, event))

    stamped.sort(key=lambda item: item[0])

    anchors = [item for item in stamped if item[1].get("EventID") in ANCHORS]
    incidents = []
    current = []

    for moment, event in anchors:
        if current and moment - current[-1][0] > WINDOW:
            incidents.append(current)
            current = []
        current.append((moment, event))

    if current:
        incidents.append(current)

    results = []

    for incident in incidents:
        start = incident[0][0] - WINDOW
        end = incident[-1][0] + WINDOW
        group = [e for m, e in stamped if start <= m <= end
                 and e.get("EventID") in (41, 6008, 1001, 1074)]
        planned = any(_is(e, 1074) for e in group)
        # A planned restart is the explanation only when nothing worse shows.
        label, confidence, evidence, advice = _classify(group, planned)

        results.append({
            "time": incident[0][1].get("Time", ""),
            "conclusion": label,
            "confidence": confidence,
            "evidence": evidence,
            "advice": advice,
            "events": sorted({e.get("EventID") for e in group}),
        })

    results.reverse()

    if len(results) >= 3:
        unexplained = sum(
            1 for item in results if item["confidence"] == "medium"
        )
        results[0]["pattern"] = (
            f"{len(results)} unexpected restarts in this period"
            + (f", {unexplained} with no software cause" if unexplained else "")
            + ". Repeated restarts deserve hardware checks."
        )

    return results
