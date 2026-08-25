import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from log_analyzer import (
    parse_logs,
    filter_by_time_window,
    count_errors_by_module,
    identify_alert_modules,
    sample_error_messages,
    generate_alert_report,
)

SAMPLE_LINES = [
    "2026-08-23 10:15:32|ERROR|api.orders|Timeout connecting to database",
    "2026-08-23 10:15:33|INFO|api.users|User login successful",
    "2026-08-23 10:15:34|ERROR|api.payments|Payment gateway unreachable",
    "2026-08-23 10:15:35|WARN|api.orders|Retry attempt 1 for order ORD123",
    "2026-08-23 10:16:01|ERROR|api.orders|Timeout connecting to database",
    "2026-08-23 10:16:20|ERROR|api.orders|Database connection pool exhausted",
]


def test_parse_logs_basic():
    records = parse_logs(SAMPLE_LINES)
    assert len(records) == 6
    assert records[0]["level"] == "ERROR"
    assert records[0]["module"] == "api.orders"
    assert isinstance(records[0]["timestamp"], datetime)


def test_parse_logs_skips_malformed_lines():
    lines = SAMPLE_LINES + ["not a valid log line"]
    records = parse_logs(lines)
    assert len(records) == 6


def test_parse_logs_skips_bad_timestamp():
    lines = ["not-a-date|ERROR|api.orders|Something broke"]
    records = parse_logs(lines)
    assert records == []


def test_parse_logs_skips_unknown_level():
    lines = ["2026-08-23 10:15:32|VERBOSE|api.orders|Something happened"]
    records = parse_logs(lines)
    assert records == []


def test_count_errors_by_module():
    records = parse_logs(SAMPLE_LINES)
    counts = count_errors_by_module(records)
    assert counts["api.orders"] == 3
    assert counts["api.payments"] == 1
    assert "api.users" not in counts  # only INFO, no errors


def test_identify_alert_modules_default_threshold():
    records = parse_logs(SAMPLE_LINES)
    counts = count_errors_by_module(records)
    alerts = identify_alert_modules(counts, threshold=2)
    assert alerts == ["api.orders"]  # 3 errors > 2, payments has only 1


def test_identify_alert_modules_no_alerts_when_threshold_high():
    records = parse_logs(SAMPLE_LINES)
    counts = count_errors_by_module(records)
    alerts = identify_alert_modules(counts, threshold=10)
    assert alerts == []


def test_sample_error_messages():
    records = parse_logs(SAMPLE_LINES)
    messages = sample_error_messages(records, "api.orders", limit=2)
    assert len(messages) == 2
    assert "Timeout connecting to database" in messages


def test_filter_by_time_window():
    records = parse_logs(SAMPLE_LINES)
    # Only keep records from 10:16:00 onward
    since = datetime(2026, 8, 23, 10, 16, 0)
    filtered = filter_by_time_window(records, since=since)
    assert len(filtered) == 2
    assert all(r["timestamp"] >= since for r in filtered)


def test_generate_alert_report_contains_key_sections():
    records = parse_logs(SAMPLE_LINES)
    report = generate_alert_report(records, threshold=2)
    assert "LOG ANALYSIS & ALERT REPORT" in report
    assert "ERROR COUNT BY MODULE" in report
    assert "MODULES EXCEEDING THRESHOLD" in report
    assert "api.orders" in report


def test_generate_alert_report_empty_input():
    assert generate_alert_report([]) == "No log records to report."


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
