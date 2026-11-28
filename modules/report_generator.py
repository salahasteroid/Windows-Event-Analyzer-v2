from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from modules.event_data import format_event_data_item
from modules.i18n import (
    default_language, language as current_language, pick, reset_language,
    set_language, tr
)
from modules.paths import get_reports_dir
from modules.time_range import parse_event_time

SEVERITY_ORDER = ("CRITICAL", "HIGH", "MEDIUM", "LOW")

CONFIDENCE_KEYS = {
    "high": "conf_high",
    "medium": "conf_medium",
    "low": "conf_low",
}

REPORT_STYLE = """
:root { color-scheme: light dark; --bg:#f6f7f9; --card:#fff; --fg:#1f2328;
  --muted:#59636e; --line:#d8dee4; --critical:#b42318; --high:#c4570c;
  --medium:#a16207; --low:#2f6f3e; --link:#0a58ca; --soft:#f1f3f5; }
@media (prefers-color-scheme: dark) { :root { --bg:#14161a; --card:#1d2025;
  --fg:#e6e8eb; --muted:#9aa4af; --line:#343a42; --critical:#ff8a80;
  --high:#ffb074; --medium:#f2cc60; --low:#7fd18b; --link:#7db4ff;
  --soft:#262a31; } }
* { box-sizing:border-box; }
body { font-family:"Segoe UI",Arial,sans-serif; margin:0; padding:24px 16px;
  background:var(--bg); color:var(--fg); line-height:1.5; }
main { max-width:960px; margin:0 auto; }
h1 { margin:0 0 4px; font-size:1.6rem; }
h2 { font-size:1.15rem; margin:28px 0 10px; }
.sub { color:var(--muted); margin:0 0 18px; }
a { color:var(--link); }
.chips { display:flex; flex-wrap:wrap; gap:8px; margin:12px 0; }
.chip { border:1px solid var(--line); background:var(--card); border-radius:999px;
  padding:4px 12px; font-size:.9rem; }
.start { background:var(--card); border:1px solid var(--line); border-radius:10px;
  padding:12px 18px; }
.start ol { margin:6px 0 0; padding-inline-start:22px; }
.card { background:var(--card); border:1px solid var(--line);
  border-inline-start:6px solid var(--line); border-radius:10px; margin:14px 0;
  padding:14px 18px; }
.card.sev-critical { border-inline-start-color:var(--critical); }
.card.sev-high { border-inline-start-color:var(--high); }
.card.sev-medium { border-inline-start-color:var(--medium); }
.card.sev-low { border-inline-start-color:var(--low); }
.card header { display:flex; flex-wrap:wrap; align-items:center; gap:8px 12px; }
.card h3 { margin:0; font-size:1.1rem; flex:1 1 280px; }
.badge { font-size:.75rem; font-weight:700; text-transform:uppercase; letter-spacing:.04em; color:#fff;
  padding:2px 10px; border-radius:999px; background:var(--muted); }
.badge.critical { background:var(--critical); } .badge.high { background:var(--high); }
.badge.medium { background:var(--medium); } .badge.low { background:var(--low); }
@media (prefers-color-scheme: dark) { .badge { color:#14161a; } }
.meta { color:var(--muted); font-size:.88rem; margin:4px 0 0; }
.card h4 { margin:14px 0 4px; font-size:.82rem; text-transform:uppercase;
  letter-spacing:.05em; color:var(--muted); }
.card p { margin:4px 0; }
.card ol, .card ul { margin:4px 0; padding-inline-start:22px; }
.card li { margin:3px 0; }
.learn { background:var(--soft); border-radius:8px; padding:10px 14px; }
.note { color:var(--muted); font-size:.88rem; }
.pill { display:inline-block; font-size:.75rem; border:1px solid var(--line);
  border-radius:999px; padding:1px 8px; margin-inline-start:6px; }
details { margin-top:12px; } summary { cursor:pointer; color:var(--muted); }
table { border-collapse:collapse; margin:8px 0; }
th, td { border:1px solid var(--line); padding:4px 10px; text-align:start;
  vertical-align:top; }
pre { white-space:pre-wrap; word-break:break-word; background:var(--soft);
  padding:8px 10px; border-radius:6px; margin:6px 0; }
@media print { body { background:#fff; padding:0; } .card { break-inside:avoid; }
  details::details-content { content-visibility:visible; } }
"""


def _text(value):

    return escape(str(value), quote=True)


def _safe_link(url, label):

    if not isinstance(url, str) or not url:
        return ""

    try:
        parsed_url = urlsplit(url)
    except ValueError:
        return ""

    if parsed_url.scheme.lower() not in ("http", "https") or not parsed_url.netloc:
        return ""

    return (
        f'<a href="{_text(url)}" target="_blank" rel="noopener noreferrer">'
        f"{_text(label)}</a>"
    )


def _severity_class(severity_text):

    severity = str(severity_text)

    return severity.lower() if severity in SEVERITY_ORDER else "low"


def _moment(event):

    return parse_event_time(event.get("Time", ""))


def group_for_report(events):
    """One entry per (provider, Event ID, level): the problems, worst first.

    Each group is {"events", "latest", "count", "first_time", "last_time"}.
    """

    groups = {}

    for event in events:

        key = (
            str(event.get("Source", "")).casefold(),
            event.get("EventID"),
            event.get("LevelName", ""),
        )
        groups.setdefault(key, []).append(event)

    result = []

    for members in groups.values():

        stamped = [
            (moment, event)
            for event in members
            if (moment := _moment(event)) is not None
        ]
        stamped.sort(key=lambda item: item[0])

        latest = stamped[-1][1] if stamped else members[0]

        result.append({
            "events": members,
            "latest": latest,
            "count": len(members),
            "first_time": stamped[0][1].get("Time", "") if stamped else "",
            "last_time": stamped[-1][1].get("Time", "") if stamped else "",
        })

    def sort_key(group):
        analysis = group["latest"].get("Analysis") or {}
        severity = analysis.get("severity")
        severity = severity if isinstance(severity, (int, float)) else 0
        return (-severity, -group["count"], str(group["latest"].get("EventID")))

    result.sort(key=sort_key)

    return result


def _online_html(online_lookup):

    status = online_lookup.get("status")

    if status == "found":

        confidence = online_lookup.get("confidence", "medium")
        label = tr(CONFIDENCE_KEYS.get(confidence, "conf_medium"))
        note = (
            online_lookup.get("confidence_note") or ""
            if current_language() == "en" else ""
        )

        title = online_lookup.get("title", "")
        link = _safe_link(online_lookup.get("url"), title) or _text(title)

        html = (
            f"<p><strong>{link}</strong>"
            f'<span class="pill">{_text(label)}</span></p>'
        )

        if online_lookup.get("summary"):
            html += f"<p>{_text(online_lookup['summary'])}</p>"

        if online_lookup.get("cause"):
            html += (
                "<p><strong>Main reason:</strong> "
                f"{_text(online_lookup['cause'])}</p>"
            )

        if online_lookup.get("resolution"):
            html += (
                "<p><strong>Microsoft's solution:</strong> "
                f"{_text(online_lookup['resolution'])}</p>"
            )
        elif online_lookup.get("article_error"):
            html += (
                '<p class="note">Could not load the full article: '
                f"{_text(online_lookup['article_error'])}</p>"
            )

        if note:
            html += f'<p class="note">{_text(note)}</p>'

        alternatives = [
            _safe_link(item.get("url"), item.get("title", ""))
            for item in online_lookup.get("alternatives", [])
            if isinstance(item, dict)
        ]
        alternatives = [item for item in alternatives if item]

        if alternatives:
            html += (
                f'<p class="note">{_text(tr("other"))}: '
                + " &middot; ".join(alternatives)
                + "</p>"
            )

        return html

    if status == "error":
        return (
            f'<p class="note">{_text(tr("offline"))}</p>'
            f'<p class="note">{_text(tr("reason"))}: '
            f"{_text(online_lookup.get('error', ''))}</p>"
        )

    if status == "no_match":
        return f'<p class="note">{_text(tr("no_match"))}</p>'

    if status == "skipped":
        return f'<p class="note">{_text(tr("skipped"))}</p>'

    return f'<p class="note">{_text(tr("none"))}</p>'


def _error_codes_html(analysis):

    entries = analysis.get("error_codes")

    if not entries and analysis.get("error_code"):
        entries = [{
            "code": analysis.get("error_code"),
            "description": analysis.get("error_description", ""),
        }]

    if not entries:
        return ""

    rows = "".join(
        f"<tr><td>{_text(entry.get('code', ''))}</td>"
        f"<td>{_text(entry.get('description', ''))}</td></tr>"
        for entry in entries
    )

    return (
        f"<h4>{_text(tr('codes'))}</h4>"
        f"<table><tr><th>{_text(tr('code'))}</th>"
        f"<th>{_text(tr('meaning'))}</th></tr>{rows}</table>"
    )


def _details_html(event, analysis):

    parts = []

    message = event.get("Message", "")

    if message:
        parts.append(f"<h4>{_text(tr('message'))}</h4><pre>{_text(message)}</pre>")

    parts.append(_error_codes_html(analysis))

    event_data = event.get("Data", [])

    if event_data:
        items = "".join(
            f"<li>{_text(format_event_data_item(item, index))}</li>"
            for index, item in enumerate(event_data, start=1)
        )
        parts.append(f"<h4>{_text(tr('data'))}</h4><ul>{items}</ul>")

        if not message:
            parts.append(
                '<p class="note">Windows did not provide a plain-language '
                "message; field meanings depend on the Event ID and source."
                "</p>"
            )

    facts = [
        (tr("computer"), event.get("Computer", "")),
        (tr("log"), event.get("Channel", "")),
        (tr("level"), event.get("LevelName", "")),
        (tr("time"), event.get("Time", "")),
    ]
    rows = "".join(
        f"<tr><th>{_text(name)}</th>"
        f'<td><bdi dir="ltr">{_text(value)}</bdi></td></tr>'
        for name, value in facts
        if value
    )
    parts.append(f"<h4>{_text(tr('event'))}</h4><table>{rows}</table>")

    return "".join(parts)


def _name(analysis, event):

    if not analysis.get("known", True):
        return f"{tr('unknown')} ({event.get('Source', '')} {event.get('EventID', '')})"

    return pick(analysis, "name") or tr("unknown")


def _card_html(group, number):

    event = group["latest"]
    analysis = event.get("Analysis") or {}
    severity = str(analysis.get("severity_text", "LOW"))
    css = _severity_class(severity)

    count = group["count"]
    occurrence = tr("once") if count == 1 else tr("times", n=count)
    when = ""

    def stamp(value):
        return f'<bdi dir="ltr">{_text(value)}</bdi>'

    if count > 1 and group["first_time"] and group["last_time"]:
        when = (
            f" · {_text(tr('first'))} {stamp(group['first_time'])}"
            f" · {_text(tr('last'))} {stamp(group['last_time'])}"
        )
    elif group["last_time"]:
        when = f" · {stamp(group['last_time'])}"

    solutions = pick(analysis, "solutions") or []
    solutions_html = (
        f"<h4>{_text(tr('todo'))}</h4><ol>"
        + "".join(f"<li>{_text(item)}</li>" for item in solutions)
        + "</ol>"
        if solutions else ""
    )

    verified = _safe_link(analysis.get("reference"), tr("official"))
    verified_html = (
        f'<p class="note">{verified} ({_text(tr("checked"))} '
        f"<bdi dir=\"ltr\">{_text(analysis.get('verified', ''))}</bdi>)</p>"
        if verified else ""
    )

    online_lookup = analysis.get("online_lookup") or {}
    reference = _safe_link(
        online_lookup.get("search_url") or analysis.get("search_url"),
        tr("search"),
    )

    insights = analysis.get("insights") or []
    insights_html = (
        f"<h4>{_text(tr('says'))}</h4><ul>"
        + "".join(f"<li>{_text(item)}</li>" for item in insights)
        + "</ul>"
        if insights else ""
    )

    basis = analysis.get("severity_basis")
    basis_html = (
        f'<p class="note">{_text(basis)}.</p>'
        if basis and current_language() == "en" else ""
    )

    cause = pick(analysis, "cause") or ""
    english_only = (
        current_language() == "ar"
        and not analysis.get("cause_ar")
        and tr("no_text_ar")
    )
    cause_html = f"<p>{_text(cause)}</p>"

    if english_only:
        cause_html += f'<p class="note">{_text(tr("no_text_ar"))}</p>'

    return f"""
<article class="card sev-{css}" id="problem-{number}">
  <header>
    <span class="badge {css}">{_text(tr(severity) if severity in SEVERITY_ORDER else severity)}</span>
    <h3>{_text(_name(analysis, event))}</h3>
  </header>
  <p class="meta">{_text(tr('event'))} <bdi>{_text(event.get('EventID', ''))}</bdi> ·
    <bdi>{_text(event.get('Source', ''))}</bdi> · {_text(event.get('LevelName', ''))} ·
    {_text(tr('seen'))} {_text(occurrence)}{when}</p>
  <h4>{_text(tr('means'))}</h4>
  {cause_html}
  {basis_html}
  {insights_html}
  {solutions_html}
  <h4>{_text(tr('microsoft'))}</h4>
  {verified_html}
  <div class="learn">{_online_html(online_lookup)}
    <p class="note">{reference}</p></div>
  <details><summary>{_text(tr('details'))}</summary>
  {_details_html(event, analysis)}</details>
</article>
"""


def _overview_html(groups, total):

    counts = {name: 0 for name in SEVERITY_ORDER}

    for group in groups:
        analysis = group["latest"].get("Analysis") or {}
        counts[_severity_class(analysis.get("severity_text")).upper()] += group["count"]

    chips = "".join(
        f'<span class="chip"><strong>{counts[name]}</strong> {_text(tr(name))}</span>'
        for name in SEVERITY_ORDER
        if counts[name]
    )

    urgent = [
        (number, group) for number, group in enumerate(groups, start=1)
        if _severity_class(
            (group["latest"].get("Analysis") or {}).get("severity_text")
        ) in ("critical", "high", "medium")
    ][:3]

    if urgent:
        items = "".join(
            f'<li><a href="#problem-{number}">'
            f"{_text(_name(group['latest'].get('Analysis') or {}, group['latest']))}"
            f"</a> &mdash; {_text(tr('event'))} "
            f"<bdi>{_text(group['latest'].get('EventID', ''))}</bdi>, "
            f"{group['count']}&times;</li>"
            for number, group in urgent
        )
        start = (
            f'<div class="start"><strong>{_text(tr("start"))}</strong>'
            f"<ol>{items}</ol></div>"
        )
    else:
        start = (
            f'<div class="start"><strong>{_text(tr("no_urgent"))}</strong> '
            f"{_text(tr('low_only'))}</div>"
        )

    return (
        f'<p class="sub">{_text(tr("summary", events=total, kinds=len(groups)))}</p>'
        f'<div class="chips">{chips}</div>{start}'
    )


def generate_html_report(events, output_dir=None, language=None):
    """Write event_report.html. language: "en" (default) or "ar"."""

    token = set_language(language if language is not None else default_language())

    try:
        _write_report(events, output_dir)
    finally:
        reset_language(token)


def _write_report(events, output_dir):

    output_dir = (
        get_reports_dir()
        if output_dir is None
        else Path(output_dir)
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    groups = group_for_report(events)
    lang = current_language()

    if groups:
        body = (
            _overview_html(groups, len(events))
            + f"<h2>{_text(tr('problems'))}</h2>"
            + "".join(
                _card_html(group, number)
                for number, group in enumerate(groups, start=1)
            )
        )
    else:
        body = f'<p class="sub">{_text(tr("no_events"))}</p>'

    direction = "rtl" if lang == "ar" else "ltr"

    html = f"""<!DOCTYPE html>
<html lang="{lang}" dir="{direction}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_text(tr('title'))}</title>
<style>{REPORT_STYLE}</style>
</head>
<body>
<main>
<h1>{_text(tr('title'))}</h1>
{body}
</main>
</body>
</html>
"""

    with open(
        output_dir / "event_report.html",
        "w",
        encoding="utf-8"
    ) as file:

        file.write(html)
