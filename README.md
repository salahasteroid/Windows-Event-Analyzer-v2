# Windows Event Analyzer

A Windows Event Log analysis tool for System Administrators and IT Professionals.

It reads the System log (live, from an offline EVTX file, or from remote
computers), explains events in plain language, finds patterns across events
with editable rules, scores system health, compares each run with the
previous one, and writes HTML reports.

Version 2.1.0

---

# Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Requirements](#requirements)
- [Run as a standalone Windows app](#run-as-a-standalone-windows-app)
  - [The window: screens](#the-window-screens)
- [Build the executable](#build-the-executable)
- [Run from source](#run-from-source)
- [Usage](#usage)
  - [Logs, filters and exports](#logs-filters-and-exports)
  - [Command line and scheduled runs](#command-line-and-scheduled-runs)
  - [Events without a definition](#events-without-a-definition)
- [Customizing the databases](#customizing-the-databases)
  - [Adding new event definitions](#adding-new-event-definitions)
  - [Adding new error codes](#adding-new-error-codes)
  - [Correlation rules](#correlation-rules)
  - [Changes without rebuilding the .exe](#changes-without-rebuilding-the-exe)
- [Health score](#health-score)
- [Trend analysis](#trend-analysis)
- [Reports generated](#reports-generated)
- [Where files are stored](#where-files-are-stored)
- [Tests](#tests)
- [Privacy and security notes](#privacy-and-security-notes)
- [Roadmap](#roadmap)
- [Author](#author)

---

# Features

## Event collection

- Read the live Windows **System**, **Application** and **Security** logs
  (Security by selected audit Event IDs)
- Read offline **EVTX** files
- Analyze the previous 24 hours by default; in the executable, enter a custom
  start and end time (local time) for either source
- Filter by Windows event level; Critical, Error and Warning are selected by
  default
- Filter the result pane by level after analysis, and stop collection or
  processing with the Stop button or the Esc key
- Run unattended from the command line / Task Scheduler with filters, CSV/JSON/
  XML export, syslog forwarding, e-mail and a health-score exit code
- **Test connection** button for remote computers before a run
- Query up to 20 authorized remote computers by IP using a local or domain
  account; collection runs concurrently for up to five computers
- Optionally remember the IP list and domain locally, or forget both from the
  app; passwords are entered for each run and are never saved
- Extract Event ID, Source, Level, Computer and Timestamp
- Extract Event Data with field names and plain-language hints for common raw
  values such as hexadecimal numbers and GUIDs
- Show the message text Windows displays for an event: it is taken from the
  event XML when present, otherwise looked up from the provider's message
  tables (when the provider is not installed on the PC, for example for some
  remote logs, the Event Data fields are shown instead)
- Export raw XML, one file per event

## Event analysis

- **Event definitions** (JSON): about 60 common System-log events, matched by
  Event ID **and provider** (the same ID means different things in different
  providers)
- **Error codes** (JSON): Win32, HRESULT and NTSTATUS codes and common
  bugcheck codes. Every known code found in an event is explained, in any hex
  spelling
- **Severity**: from the definition; events without a definition get a
  severity from their Windows level (Critical, Error, Warning)
- **Correlation rules** (`database/rules.json`): event combinations inside a
  time window, repeat counts, provider filters. The same rules produce the
  findings, the recommendations and the health-score penalties
- **Health score** from all Critical, Error and Warning events, with a
  breakdown of what lowered it
- **Trend analysis**: each live or remote run is compared with the previous
  run (new, increased, decreased and no-longer-seen events)
- **Microsoft Learn lookup** for up to 20 of the most common unique
  warning/error event IDs per analysis, showing the article's Cause and
  Resolution sections when available
- **Your own data**: add or change definitions, error codes and rules in a
  folder next to your user profile without rebuilding the executable

## Reporting

- Analysis output in the application window
- `event_report.html`: every analyzed event
- `dashboard.html`: health score, what lowered it, trends, findings,
  recommendations, top Event IDs and severity counts
- XML export of each event

---

# How it works

```text
collect events  ->  analyze each event  ->  evaluate rules  ->  score, trends  ->  reports
(live / EVTX /      definition (by ID      (database/          (health score,     (HTML, XML,
 remote)             and provider),         rules.json)         history.json)      window)
                    error codes,
                    Microsoft Learn
```

1. **Collect.** `event_reader.py` (live and remote) or `evtx_reader.py`
   (offline) return events inside the chosen time range and levels.
2. **Analyze each event.** `analyzer.py` finds the definition for the Event ID
   and provider, explains every known error code in the Event Data, and adds
   the Microsoft Learn result.
3. **Evaluate rules once.** `rules_engine.py` applies `database/rules.json` to
   all events. Its result feeds the findings (`correlation_engine.py`), the
   recommendations (`recommendation_engine.py`) and the health score
   (`health_score.py`).
4. **Compare with the last run.** `trend_engine.py` reads and updates
   `history.json` (live and remote runs only).
5. **Report.** `report_generator.py`, `dashboard_generator.py` and
   `xml_exporter.py` write the files.

---

# Project structure

```text
EventAnalyzer
│
├── main.py                      Entry point: the analysis run. The packaged
│                                .exe opens the modern window
│                                (modules/webui); the classic Tkinter window
│                                (modules/app_ui.py) is the fallback
├── build.bat                    Builds dist\WindowsEventAnalyzer.exe
├── WindowsEventAnalyzer.spec    PyInstaller settings (bundled data, version)
├── version_info.txt             File properties of the .exe (keep in step with
│                                modules/version.py)
├── requirements.txt             Runtime dependencies
├── requirements-build.txt       Build dependencies (PyInstaller)
│
├── database
│   ├── event_definitions.json   Event explanations, by Event ID and provider
│   ├── error_codes.json         Error code explanations
│   ├── rules.json               Correlation rules and health-score settings
│   └── error_code_lookup.py     Error code lookup
│
├── modules
│   ├── analyzer.py              Per-event analysis (definition, error codes)
│   ├── app_ui.py                Window of the packaged app
│   ├── correlation_engine.py    Findings from the rule results
│   ├── cli.py                   Command-line / scheduled mode, e-mail
│   ├── dashboard_charts.py      SVG charts for the dashboard
│   ├── dashboard_generator.py   dashboard.html
│   ├── database_loader.py       Loads and caches the JSON databases, custom folder
│   ├── diagnostics.py           Support file written when a run fails
│   ├── event_catalog.py         Finds a definition by Event ID and provider
│   ├── event_channels.py        Supported logs (System, Application, Security)
│   ├── event_data.py            Event Data field names and plain-language hints
│   ├── event_filter.py          Event ID / provider / keyword filters
│   ├── event_grouping.py        Repeated events collapsed with a count
│   ├── event_levels.py          Event level names and defaults
│   ├── event_reader.py          Live and remote log reader
│   ├── evtx_reader.py           Offline EVTX reader
│   ├── exporters.py             CSV, JSON, combined XML and syslog output
│   ├── health_score.py          Health score and its breakdown
│   ├── i18n.py                  Report language (English / Arabic)
│   ├── insights.py              Findings read from each event's own data
│   ├── internet_lookup.py       Microsoft Learn lookup
│   ├── message_formatter.py     Message text from the provider's message tables
│   ├── paths.py                 Program, reports and user-data folders
│   ├── recommendation_engine.py Priority actions from the rule results
│   ├── reboot_analysis.py       Cause of each restart (41/6008/1001/1074)
│   ├── remote_check.py          "Test connection" for a remote computer
│   ├── remote_settings.py       Saved IP list and domain
│   ├── remote_summary.py        Comparison page for several computers
│   ├── remote_targets.py        IP list parsing and limits
│   ├── report_generator.py      event_report.html
│   ├── rules_engine.py          Loads and evaluates the correlation rules
│   ├── security_summary.py      Failed logons, lockouts, account changes
│   ├── time_range.py            Time range handling
│   ├── trend_engine.py          Run history and comparison
│   ├── ui_payload.py            Data the Results screen draws (cards, charts)
│   ├── unknown_events.py        Template for events without a definition
│   ├── update_check.py          Optional "is there a newer release" check
│   ├── version.py               Version number
│   ├── xml_exporter.py          XML export
│   └── webui                    The modern window (pywebview + Edge WebView2)
│       ├── api.py               What the screens can ask Python to do
│       ├── runner.py            Runs local, file and multi-PC analyses
│       ├── store.py             Settings and run history (no passwords)
│       ├── scheduler.py         Creates the Task Scheduler job
│       ├── launcher.py          Opens the window
│       └── assets               index.html, CSS and JavaScript (offline)
│
├── tests                        Automated tests (pytest)
│
└── reports                      Output when run from source (git-ignored)
```

---

# Requirements

- 64-bit Windows 10/11. The application uses the Windows Event Log APIs and
  does not run on macOS or Linux.
- Running the packaged `.exe`: nothing else; Python is not needed.
- Running or building from source: Python 3 on Windows, and the packages in
  `requirements.txt` (`pywin32`, `python-evtx`).
- Internet access is optional and only used for the Microsoft Learn lookup.

---

# Run as a standalone Windows app

Run `WindowsEventAnalyzer.exe` on the target PC. The window lets you analyze
this PC, open an offline EVTX file, set a time range, choose the logs, or
query other PCs.

The window is a modern page shown inside a desktop window (pywebview with the
Microsoft Edge WebView2 runtime, which is part of current Windows 10/11). If
it cannot start, the classic window opens instead, so the app always works.

To open an EVTX file directly:

```cmd
WindowsEventAnalyzer.exe "C:\Logs\System.evtx"
```

## The window: screens

| Screen | What it does |
|---|---|
| **Home** | Three cards (This PC, A saved file, Other PCs), time chips (1 hour, 24 hours, 7 days, 30 days, custom), log toggles with icons and one big **Analyze** button. |
| **Progress** | Animated ring, four plain-language steps (reading logs, checking Microsoft Learn, finding causes, building reports), event counter, **Cancel** and an optional technical log. |
| **Results** | Colored health gauge, events-by-importance donut, events-over-time chart, **Fix these first** cards, the *Why did it restart?* card, the Security card, *What we noticed*, and the full problem list with search and filters. Click a problem for a side panel with what happened, numbered steps, the Microsoft article with its confidence label, **Copy steps** and **This is normal, hide it**. |
| **History** | Every analysis is saved (last 30). Score trend line, open an old result, tick two runs to see what is new, worse, better or gone. |
| **Computers** | One tile per PC (green, amber or red from its last scan), add or remove addresses, sign-in form, **Test connection** and **Scan all**. The password is kept for the session only. |
| **Settings** | Arabic / English, automatic / light / dark theme, a form to add your own event explanation, e-mail and webhook alerts, **Schedule this scan** (creates a Windows Task Scheduler job) and an update check. |
| **First run** | A short welcome, an administrator check (the Security log needs it) with a **Restart as administrator** button, and the language choice. Reopen it from Settings. |

Colors are never the only signal: every state also has an icon and a word.
The interface works offline, supports Arabic right-to-left, high-DPI screens
and keyboard use (Tab, Enter, Esc).

To preview the screens in an ordinary browser with sample data, open
`modules/webui/assets/index.html?demo` (nothing is scanned in that mode).

## Remote PCs

Enter one IP address per line (commas and semicolons also work), enter the
credentials shared by the targets, then select **Analyze Remote PCs**.

- Up to 20 IP addresses per run; collection runs for up to five PCs at once.
- Each computer's reports are kept in their own folder under
  `reports\remote\host-<ip>`, and each has its own trend history.
- Requirements on the target: authorization, valid credentials, and the
  **Remote Event Log Management** firewall rule.
- Local account: enter the username and leave Domain blank. Domain account:
  enter the domain name, or use a UPN as the username.
- **Remember IP list** and **Remember domain** keep those values locally;
  **Forget saved IPs/domain** removes them. Passwords are masked, cleared
  after the analysis starts, and never saved.

The built executable can be copied to another compatible PC or attached to a
GitHub Release.

---

# Build the executable

Build on a 64-bit Windows PC. Python is needed only on the build PC; users of
the finished executable do not need Python or pip.

```cmd
build.bat
```

The executable is created at:

```text
dist\WindowsEventAnalyzer.exe
```

What the build does:

- Bundles every file in `database\` (see `WindowsEventAnalyzer.spec`). A test
  fails if a database file is missing from the spec, so a new JSON file cannot
  be left out of the executable by accident.
- Adds the file properties (company, product, version) from `version_info.txt`.
- Does not use UPX packing, which antivirus products often flag.
- Installs PyInstaller from `requirements-build.txt`.

**Releasing a new version:** change the number in `modules/version.py` and in
`version_info.txt` (`filevers`, `prodvers`, `FileVersion`, `ProductVersion`).
A test checks that they agree.

**Before distributing widely:** the executable is not code-signed. Sign it with
your organization's certificate, otherwise SmartScreen and some antivirus
products may warn about it. Dependencies in `requirements.txt` are version
ranges; run `pip freeze` on your build PC to record exact versions if you need
reproducible builds.

---

# Run from source

Create a virtual environment:

```cmd
python -m venv venv
```

Activate it:

```cmd
venv\Scripts\activate
```

Install the runtime dependencies:

```cmd
pip install -r requirements.txt
```

---

# Usage

From source, the tool runs in the console and writes reports. The window is
part of the packaged `.exe`.

## Analyze local Windows events

```cmd
python main.py
```

The tool reads System log events from the previous 24 hours, prints the
analysis, and writes:

```text
reports\event_report.html
reports\dashboard.html
reports\xml\
reports\history.json
```

(`reports` is created in the folder you run the command from.)

## Logs, filters and exports

**Logs.** The window has a *Logs to analyze* row: System (default),
Application and Security. From source or the command line use
`--logs System,Application,Security`.

- The level selection applies to System and Application.
- The **Security** log is read by Event ID instead of level, because audit
  events are Information/Audit events. Only these IDs are collected: 1102,
  4625, 4697, 4698, 4719, 4720, 4722, 4724, 4725, 4726, 4728, 4732, 4740,
  4756, 4771. Reading it needs administrator rights (or membership in the
  *Event Log Readers* group for remote computers).
- The dashboard shows a **Security** card: failed logons, the accounts and
  sources behind them, lockouts, account/group changes, cleared logs.

**Filters** (command line): `--event-ids 41,6008,7000-7040`,
`--exclude-event-ids 10016`, `--sources dcom,disk`, `--keywords timeout`.
All given filters must match. Repeated events are also collapsed into a
*Summary of repeated events* table at the top of `event_report.html`.

**Exports** (command line): `--export csv,json` writes `events.csv` (UTF-8
with BOM, opens correctly in Excel, formulas neutralized) and `events.json`.
`--xml per_event|combined|none` chooses between one XML file per event (the
original behavior and still the default), a single `events.xml`, or none.
`--syslog host[:port] --syslog-protocol udp|tcp` forwards each analyzed event
to a syslog/SIEM server as an RFC 5424 message. Excel `.xlsx` is not
produced; the CSV file is meant for that. For a PDF, open `event_report.html`
or `dashboard.html` and use the browser's *Print to PDF* (print styles are
included).

## Event-specific findings and support file

Besides the general advice for an Event ID, the report card has a **What this
event says** section built from that event's own data: the blue-screen code
and its name (Event 41), the service involved and the reason Windows gave
(7000, 7001, 7009, 7011, 7023, 7024, 7031, 7034), newly installed services and
whether they run from a suspicious folder (7045), the account, source address
and reason of a failed logon (4625), the computer behind an account lockout
(4740) and the component behind a DCOM warning (10016).

If an analysis fails, the window shows the actual error and writes
`diagnostics.txt` next to `error.log` in the reports folder (version, Windows,
whether pywin32 is available, database size, the error). It contains no
passwords, computer lists or event contents, so it is safe to send to support.

## Automatic builds

`.github/workflows/build.yml` runs the tests on Windows, builds the `.exe`,
starts it once as a smoke test and uploads it with a SHA-256 checksum. Pushing
a tag such as `v2.5.0` also publishes a GitHub release. Signing is not part of
the workflow (it needs your certificate); sign locally with `build.bat` or add
the certificate as a repository secret.

## Why did it restart?

The dashboard has a **Why did it restart?** card. Windows records one restart
as several events (41, 6008, 1001, 1074); these are grouped and each restart
gets one conclusion with a confidence level:

| Conclusion | Evidence | Confidence |
|---|---|---|
| Blue screen (with stop code and its name) | non-zero `BugcheckCode` in Event 41, or Event 1001 | high |
| Power forced off with the power button | `PowerButtonTimestamp` set | high |
| Planned restart | Event 1074 nearby and nothing worse | high |
| Power loss or hard hang | none of the above | medium (no software evidence) |

Three or more restarts add a pattern note recommending hardware checks.

## Arabic report

Tick **Arabic report / التقرير بالعربية** in the window, or use
`--language ar` on the command line (or set the environment variable
`WEA_LANGUAGE=ar`). `event_report.html` is then right-to-left with Arabic
headings, severity names and, for the most common events, Arabic explanations
and steps (41, 6008, 10016, 7000, 7034, 7045, 55, 4625, 4740, 5719, 1129).
Events without an Arabic entry show the English text with a note, and the
event-specific findings ("What this event says") and the Microsoft Learn text
stay in English. To add Arabic for another event, add `name_ar`, `cause_ar` and
`solutions_ar` to its entry in `event_definitions.json`. The dashboard is still
English.

## Verified guidance and official links

Entries that were checked against Microsoft's own documentation carry a
`reference` (the official article) and a `verified` date. The report shows the
link even offline. Currently verified: 41, 55, 129 (storage), 153, 157, 1129,
5719, 6008, 7000, 7011 and 10016; 4625 and 4740 were reviewed against
Microsoft's guidance but have no single official article. Add the same two
fields to your own entries once you have checked them.

## Alerts

`--webhook https://...` posts a short summary (every computer, worst first)
as `{"text": "..."}` JSON, which Microsoft Teams and Slack incoming webhooks
accept. Only `https://` addresses (or localhost) are allowed. A failed webhook
or e-mail is reported but does not change the exit code.

## Command line and scheduled runs

Any argument starting with `-` runs without a window, also from the packaged
`.exe`:

```cmd
WindowsEventAnalyzer.exe --logs System,Application --hours 24 --export csv --quiet
```

| Option | Meaning |
|---|---|
| `--hours N` / `--start` / `--end` | Time range (ISO 8601, UTC if no zone) |
| `--levels critical,error,warning` | Levels to collect |
| `--evtx file.evtx` | Analyze a saved file |
| `--hosts 10.0.0.5,10.0.0.6` / `--hosts-file list.txt` | Remote computers |
| `--user`, `--domain` | Remote account; the password is read from the environment variable `WEA_PASSWORD` (change the name with `--password-env`). There is deliberately no password option. |
| `--output-dir` | Where reports go |
| `--email-to`, `--email-from`, `--smtp host[:port]`, `--smtp-user` | Mail the dashboard of the lowest-scoring computer (STARTTLS; password from `WEA_SMTP_PASSWORD`) |
| `--fail-below SCORE` | Exit code 1 when a health score is lower |
| `--quiet` | Only result lines |
| `--language ar` | Arabic event report |
| `--webhook URL` | Post a summary to a Teams/Slack-style webhook |
| `--check-update` | Look for a newer release and exit |

Exit codes: `0` finished, `1` score below `--fail-below`, `2` bad arguments or
nothing could be analyzed, `3` some remote computers failed. With several
remote computers, `reports\remote\summary.html` compares them (lowest score
first). The packaged `.exe` has no console, so run it from Task Scheduler and
read the exit code, the reports or `%LOCALAPPDATA%\WindowsEventAnalyzer\last_run.log`
(only written if there is no console).

Task Scheduler example (daily at 07:00, run as an account that may read the
logs; set `WEA_PASSWORD` as a machine/user environment variable for remote
runs):

```cmd
schtasks /Create /TN "Event Analyzer" /SC DAILY /ST 07:00 /RL HIGHEST ^
  /TR "\"C:\Tools\WindowsEventAnalyzer.exe\" --logs System,Security --export csv --quiet --fail-below 80"
```

## Events without a definition

When events have no entry in `event_definitions.json`, a file
`unknown_events_template.json` is written next to the reports. It lists each
unknown Event ID and provider with how often it was seen and an example
message. Fill in `name`, `cause`, `severity` and `solutions`, delete the
`_` hint fields (they are ignored anyway) and copy the entries into your
custom database folder (see
[Changes without rebuilding the .exe](#changes-without-rebuilding-the-exe)).
Entries with an empty name or cause are ignored until completed.

## Analyze an EVTX file

Export an EVTX file from Event Viewer:

```text
Event Viewer
    Windows Logs
        System
            Save All Events As...
```

Then run:

```cmd
python main.py System.evtx
```

or

```cmd
python main.py "C:\Logs\System.evtx"
```

In the executable, the start and end time fields also apply to EVTX files.
Times are entered in local time; records outside the selected period are
excluded. Offline EVTX runs are not added to the trend history.

---

# Customizing the databases

All three databases are JSON files in the `database` folder. Entries are
checked when the application starts: an incomplete entry or a rule with a
mistake is skipped and a warning is printed, it does not stop the analysis.
Restart the application after editing.

## Adding new event definitions

Edit:

```text
database/event_definitions.json
```

Example:

```json
"7000": {
    "name": "Service failed to start",
    "sources": ["Service Control Manager"],
    "cause": "A service could not start",
    "severity": 55,
    "solutions": [
        "Read the error in the event text",
        "Check the service account and its dependencies"
    ]
}
```

| Field | Meaning |
|---|---|
| key (`"7000"`) | The Event ID, as text |
| `name` | Short title |
| `sources` | Provider names (the Source column; case does not matter). The definition only applies to events from these providers. Optional |
| `cause` | Plain-language explanation |
| `severity` | 0-100: 90+ Critical, 70+ High, 40+ Medium, below that Low |
| `solutions` | List of suggested steps |

`name`, `cause`, `severity` and `solutions` are required.

If one Event ID is used by several providers, give a list of definitions:

```json
"19": [
    { "name": "...", "sources": ["Provider-A"], "cause": "...", "severity": 5,  "solutions": ["..."] },
    { "name": "...", "sources": ["Provider-B"], "cause": "...", "severity": 55, "solutions": ["..."] }
]
```

A definition without `sources` applies to any provider. When both a
provider-specific and a generic definition exist for an Event ID, the
provider-specific one is used.

## Adding new error codes

Edit:

```text
database/error_codes.json
```

Example:

```json
"0x80070005": {
    "description": "Access denied",
    "recommendation": "Verify permissions and run as Administrator"
}
```

- Write codes as `0x` plus eight hex digits in lower case. Events may spell
  them in any case or length (`0X80070005`, `0x5`); they are matched after
  normalizing.
- Every known code found in an event's data is explained, not only the first.
- Add `"event_ids": [1001]` to an entry that should only be used for those
  Event IDs. The bugcheck (blue screen) codes work this way, because the same
  number means something else in other events.

## Correlation rules

Edit:

```text
database/rules.json
```

A rule finds a pattern across events and produces the finding text, the
recommendations and an optional health-score penalty:

```json
{
  "id": "disk-ntfs-chain",
  "title": "Disk errors with NTFS corruption",
  "finding": "Disk errors and NTFS corruption detected. Storage subsystem failure is likely.",
  "recommendations": ["Backup critical data immediately.", "Run CHKDSK /F."],
  "all_of": [{"id": 7, "sources": ["disk"]}, 55],
  "min_count": 1,
  "window_minutes": 360,
  "severity": 95,
  "score_penalty": 20,
  "suppresses": ["disk-bad-blocks", "ntfs-corruption"]
}
```

| Field | Meaning |
|---|---|
| `id` | Unique name of the rule |
| `title` | Short name, shown in the health-score breakdown |
| `finding` | Text shown under Correlation Findings |
| `recommendations` | Actions added to Priority Actions (repeated ones are shown once) |
| `all_of` / `any_of` | Use exactly one. `all_of`: every listed event must occur. `any_of`: at least `min_count` of the listed events |
| event entry | An Event ID (`55`), or `{"id": 7, "sources": ["disk"]}` to also require the provider |
| `min_count` | For `all_of`, how many times each event must occur; for `any_of`, how many events in total. Default 1 |
| `window_minutes` | The events must happen within this many minutes of each other. If events have no usable time, the window is not applied |
| `severity` | 0-100; the most severe findings are listed first |
| `score_penalty` | Points taken off the health score. Default 0 |
| `suppresses` | Ids of more general rules to hide when this rule matches |

The shipped rules cover power loss and crashes, disk and file system failure,
repeated storage errors, low disk space, failing services and drivers, domain
and Group Policy connectivity, time synchronization, hardware errors, display
driver resets, IP conflicts, TLS failures, cleared event logs and new
services. The test suite checks that the shipped file is valid.

## Changes without rebuilding the .exe

The built-in databases are inside the executable. To add or change entries,
put a file with the same name (`event_definitions.json`, `error_codes.json`
or `rules.json`) in:

```text
%LOCALAPPDATA%\WindowsEventAnalyzer\database\
```

- `event_definitions.json` and `error_codes.json`: your entries are added, and
  replace built-in entries with the same Event ID or code. An Event ID entry
  replaces everything built in for that ID, including all providers.
- `rules.json`: a rule with a new `id` is added; a rule with an existing `id`
  replaces the built-in one; `{"id": "dcom-noise", "disabled": true}` removes
  a built-in rule; a `health` section overrides those numbers.
- When running from source, edit the project's `database` files directly, or
  set the environment variable `WINDOWS_EVENT_ANALYZER_DATABASE_DIR` to use a
  custom folder.

When a custom file is used, the output says so ("Using custom database file").

---

# Health score

The application calculates a system health score:

```text
100%    = Healthy
80-99%  = Minor Issues
50-79%  = Moderate Issues
0-49%   = Critical Issues
```

How it is calculated (the output and the dashboard list what lowered it):

1. Critical, Error and Warning events are grouped by provider and Event ID.
   Information and Verbose events never lower the score.
2. Each group has a severity from its event definition, or from the Windows
   level when there is no definition (Critical 75, Error 45, Warning 20).
3. A group's penalty is `20 x (severity / 100)^2`, multiplied by
   `min(1 + log2(count), 2.5)`: a repeating problem costs more than a single
   one, up to a limit.
4. One provider can take at most 40 points off, so a single noisy provider
   cannot zero the score alone.
5. Matching correlation rules add their `score_penalty`.

The three numbers (20, 2.5, 40) are the `severity_factor`,
`repeat_multiplier_cap` and `per_source_cap` in the `health` section of
`database/rules.json`.

Examples: one unexpected reboot (Kernel-Power 41 with Event 6008) scores 63%;
a disk error together with NTFS corruption scores 46%; 800 DistributedCOM
warnings score 94%.

---

# Trend analysis

Live and remote runs are saved in `history.json` next to the reports (the last
30 runs). A run is compared with the latest earlier run that used the same
event-level filter.

- Counts are compared per day, so runs over different time ranges can be
  compared.
- Events are listed as **new**, **increased** or **decreased** (a change of at
  least 1.5 times and 2 events per day), or **no longer seen**.
- The first run, or a run with a different level filter, has nothing to
  compare with and becomes the starting point.
- Offline EVTX files are not tracked. A cancelled run is not recorded.
- Delete `history.json` to start over.

---

# Reports generated

## event_report.html

One card per kind of problem (same provider, Event ID and level), worst first,
with a "Start here" list at the top:

- **What it means** and **What to do**, from the built-in database
- **What Microsoft says**: the best matching Microsoft Learn article, with a
  label showing how well it fits (see below)
- **Technical details** (collapsed): message, every error code found, the event
  data with plain-language hints, computer, log and time of the latest
  occurrence

Repeated events are counted instead of listed again; the exact times are in
`events.csv` / `events.json` when you export them.

**How the Microsoft Learn match is chosen.** Only Microsoft documentation is
used; community forum posts are ignored. An article is labeled *Matches this
event* when its title names the Event ID and it is about the same provider,
*Related - check it fits* when it names the Event ID but may be about a
specific product (generic IDs such as 7000 are reused by SQL Server, Intune
and others), and *Possibly related* when the ID appears only in its text.
Up to two other articles are listed. The built-in advice is checked against
Microsoft's guidance; for example Event 10016 is documented by Microsoft as
harmless and by design, so the report says not to change DCOM permissions.

## dashboard.html

Summary dashboard including:

- Health score (with a score bar) and what lowered it
- Correlation findings and recommendations
- Trends since the previous run
- Events over time (stacked by severity) and counts by severity
- Top 10 Event IDs
- Security card (when Security events were collected)

The dashboard and report follow the system light/dark setting and print
cleanly. Optional exports are described under
[Logs, filters and exports](#logs-filters-and-exports); a comparison page for
several remote computers is `reports\remote\summary.html`.

---

# Where files are stored

| What | Packaged .exe | From source |
|---|---|---|
| Reports, XML, `history.json` | `%LOCALAPPDATA%\WindowsEventAnalyzer\reports` | `reports\` in the current folder |
| Remote PC reports | `...\reports\remote\host-<ip>` | `reports\remote\host-<ip>` |
| Microsoft Learn answers (30-day cache) | `%LOCALAPPDATA%\WindowsEventAnalyzer\cache\learn_lookup.json` | same |
| Saved IP list and domain | `%LOCALAPPDATA%\WindowsEventAnalyzer\remote_targets.json` | same |
| Your own database files | `%LOCALAPPDATA%\WindowsEventAnalyzer\database\` | the `database` folder |
| Window settings (language, theme, hidden problems, alert settings) | `%LOCALAPPDATA%\WindowsEventAnalyzer\ui_settings.json` | same |
| History of analyses shown in the window | `%LOCALAPPDATA%\WindowsEventAnalyzer\history\` | same |

The Results screen has **Dashboard**, **Full report** and **Reports folder** buttons. Passwords are never written to disk.

---

# Tests

Install pytest and run the tests from the project folder:

```cmd
pip install pytest
python -m pytest tests
```

The tests cover the rules, health score, analyzer, databases, trends, reports,
readers, remote targets and the build files. On a machine without the Windows
libraries (for example Linux) the tests use small stand-ins for them, and the
window tests are skipped when Tk is not installed.

---

# Privacy and security notes

- The Microsoft Learn lookup sends only the Event ID and provider name;
  raw event data is not sent. Answers are cached for 30 days and reused
  offline. Security events are never looked up.
- `--check-update` is the only thing that contacts GitHub, once, and only when
  you run it. Nothing about the computer or its logs is sent.
- Syslog forwarding and e-mail send event text to the server you name; use
  TLS-capable infrastructure for sensitive logs (syslog here is plain UDP/TCP).
- Remote passwords for command-line runs come from environment variables, never
  from arguments (which other users can see in the process list).
- Remote passwords are never written to disk. The saved IP list and domain are
  stored in plain text in your user profile, and can be forgotten from the app.
- Reports contain event data and computer names. Store and share them like any
  other log data.
- Use remote collection only on computers you are authorized to query.
- The executable is not code-signed unless you sign it: set the environment
  variable `SIGN_CERT_THUMBPRINT` to a code-signing certificate installed on
  the build PC and `build.bat` signs and verifies it with `signtool`.

---

# Roadmap

- Other Operational logs (PowerShell, Task Scheduler, Defender)
- Batch EVTX processing
- Native `.xlsx` export
- AI root cause analysis

---

# Author

Salah Mohammed
System Administrator / IT Manager
