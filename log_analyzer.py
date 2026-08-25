"""
log_analyzer.py
================
Log File Analyzer with Alerting

Parses pipe-delimited log lines, counts errors by module, flags
modules that exceed an alert threshold, and generates a report
(with optional time filtering and JSON export for tools like
Slack / PagerDuty).

Line format:
    TIMESTAMP|LEVEL|MODULE|MESSAGE

Example:
    2026-08-23 10:15:32|ERROR|api.orders|Timeout connecting to database
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
VALID_LEVELS = {"DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"}
DEFAULT_ALERT_THRESHOLD = 2


# ---------------------------------------------------------------------------
# 1. Parsing
# ---------------------------------------------------------------------------
def parse_logs(lines: Iterable[str]) -> list[dict]:
    """
    Parse raw pipe-delimited log lines into a list of dicts.

    Each dict has keys: timestamp (datetime), level, module, message.
    Malformed lines are skipped with a printed warning rather than
    raising, so one bad line doesn't abort the whole run.
    """
    records = []
    for lineno, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            continue

        parts = line.split("|", maxsplit=3)
        if len(parts) != 4:
            print(f"[parse_logs] Skipping malformed line {lineno}: {raw!r}")
            continue

        ts_str, level, module, message = (p.strip() for p in parts)

        try:
            timestamp = datetime.strptime(ts_str, TIMESTAMP_FORMAT)
        except ValueError:
            print(f"[parse_logs] Skipping line {lineno}: bad timestamp {ts_str!r}")
            continue

        level = level.upper()
        if level not in VALID_LEVELS:
            print(f"[parse_logs] Skipping line {lineno}: unknown level {level!r}")
            continue

        records.append(
            {
                "timestamp": timestamp,
                "level": level,
                "module": module,
                "message": message,
            }
        )

    return records


# ---------------------------------------------------------------------------
# Stretch goal: time-based filtering
# ---------------------------------------------------------------------------
def filter_by_time_window(records: list[dict], *, hours: float = None,
                           since: datetime = None) -> list[dict]:
    """
    Return only records within a time window.

    - If `since` is given, keep records with timestamp >= since.
    - Else if `hours` is given, keep records from the last `hours`
      hours relative to the most recent record in the dataset
      (useful for static log files where "now" isn't meaningful).
    - If neither is given, all records are returned unchanged.
    """
    if not records:
        return []

    if since is None and hours is not None:
        latest = max(r["timestamp"] for r in records)
        since = latest - timedelta(hours=hours)

    if since is None:
        return records

    return [r for r in records if r["timestamp"] >= since]


# ---------------------------------------------------------------------------
# 2 & 3. Aggregation and alerting
# ---------------------------------------------------------------------------
def count_errors_by_module(records: list[dict]) -> dict[str, int]:
    """Count ERROR (and CRITICAL) level log lines per module."""
    counts: Counter[str] = Counter()
    for r in records:
        if r["level"] in ("ERROR", "CRITICAL"):
            counts[r["module"]] += 1
    return dict(counts)


def identify_alert_modules(error_counts: dict[str, int],
                            threshold: int = DEFAULT_ALERT_THRESHOLD) -> list[str]:
    """Return module names whose error count exceeds the threshold."""
    return sorted(
        (module for module, count in error_counts.items() if count > threshold),
        key=lambda m: error_counts[m],
        reverse=True,
    )


def sample_error_messages(records: list[dict], module: str, limit: int = 3) -> list[str]:
    """Return up to `limit` example error messages for a module."""
    messages = [
        r["message"] for r in records
        if r["module"] == module and r["level"] in ("ERROR", "CRITICAL")
    ]
    return messages[:limit]


# ---------------------------------------------------------------------------
# 4. Reporting
# ---------------------------------------------------------------------------
def generate_alert_report(records: list[dict], threshold: int = DEFAULT_ALERT_THRESHOLD) -> str:
    """Build a formatted, multi-section alert report as plain text."""
    if not records:
        return "No log records to report."

    error_counts = count_errors_by_module(records)
    alert_modules = identify_alert_modules(error_counts, threshold)
    level_counts = Counter(r["level"] for r in records)

    lines = []
    lines.append("=" * 55)
    lines.append("LOG ANALYSIS & ALERT REPORT")
    lines.append("=" * 55)
    lines.append(f"Total logs processed: {len(records)}")
    lines.append(f"Level breakdown: " + ", ".join(
        f"{lvl}={count}" for lvl, count in sorted(level_counts.items())
    ))
    lines.append(f"Alert threshold: >{threshold} errors per module")
    lines.append("")

    lines.append("-" * 55)
    lines.append("ERROR COUNT BY MODULE")
    lines.append("-" * 55)
    if error_counts:
        for module, count in sorted(error_counts.items(), key=lambda kv: kv[1], reverse=True):
            flag = "  <-- ALERT" if module in alert_modules else ""
            lines.append(f"{module:<20} {count:>3} error(s){flag}")
    else:
        lines.append("No errors found.")

    lines.append("")
    lines.append("-" * 55)
    lines.append("MODULES EXCEEDING THRESHOLD")
    lines.append("-" * 55)
    if alert_modules:
        for module in alert_modules:
            lines.append(f"* {module} ({error_counts[module]} errors)")
            for msg in sample_error_messages(records, module):
                lines.append(f"    - {msg}")
    else:
        lines.append("No modules exceeded the alert threshold.")

    lines.append("=" * 55)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Stretch goal: JSON export for Slack / PagerDuty integration
# ---------------------------------------------------------------------------
def export_alerts_to_json(records: list[dict], filepath: str,
                           threshold: int = DEFAULT_ALERT_THRESHOLD) -> None:
    """
    Export a machine-readable alert payload to JSON, suitable for
    piping into a Slack webhook or PagerDuty event.
    """
    error_counts = count_errors_by_module(records)
    alert_modules = identify_alert_modules(error_counts, threshold)

    payload = {
        "generated_at": datetime.now().strftime(TIMESTAMP_FORMAT),
        "total_logs": len(records),
        "threshold": threshold,
        "alerts": [
            {
                "module": module,
                "error_count": error_counts[module],
                "sample_messages": sample_error_messages(records, module),
                "severity": "critical" if error_counts[module] >= 2 * threshold else "warning",
            }
            for module in alert_modules
        ],
    }

    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


# ---------------------------------------------------------------------------
# Manual test / demo entry point
# ---------------------------------------------------------------------------
def _load_sample_lines() -> list[str]:
    sample_path = Path(__file__).parent / "data" / "sample_logs.txt"
    if sample_path.exists():
        return sample_path.read_text(encoding="utf-8").splitlines()
    return [
        "2026-08-23 10:15:32|ERROR|api.orders|Timeout connecting to database",
        "2026-08-23 10:15:33|INFO|api.users|User login successful",
        "2026-08-23 10:15:34|ERROR|api.payments|Payment gateway unreachable",
        "2026-08-23 10:15:35|WARN|api.orders|Retry attempt 1 for order ORD123",
    ]


if __name__ == "__main__":
    raw_lines = _load_sample_lines()
    parsed = parse_logs(raw_lines)
    print(generate_alert_report(parsed))

    export_alerts_to_json(parsed, "data/alerts_export.json")
    print("\nJSON alert export written to data/alerts_export.json")

    # Demo of time-based filtering: only the last 0.05 hours (3 min) of logs
    recent = filter_by_time_window(parsed, hours=0.05)
    print(f"\nRecords in last ~3 minutes of log window: {len(recent)}")
