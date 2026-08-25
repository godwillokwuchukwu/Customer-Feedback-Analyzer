# Day 23 — Mixed Data Structures

Two small data-processing tools built around parsing pipe-delimited text,
aggregating with dicts/Counters, and generating readable reports. Written
for a GitHub portfolio to show practical use of dicts, lists, `Counter`,
`datetime`, CSV/JSON export, and `pytest`.

## Projects

### 1. Customer Feedback Analyzer (`feedback_analyzer.py`)

Parses customer feedback lines like:

```
FB001|alice@example.com|Positive|Great product, love the UI|5
```

**Features**

- `parse_feedback(lines)` → list of dicts (`id`, `email`, `sentiment`, `comment`, `rating`), skipping malformed rows with a warning instead of crashing
- `analyze_sentiment(records)` → count, total rating, and average rating per sentiment (Positive / Negative / Neutral)
- `extract_keywords(records, sentiment, top_n)` → most common words used in comments for a sentiment, minus stopwords
- `generate_feedback_report(records)` → formatted multi-section text report
- `export_report_to_csv(records, filepath)` / `export_summary_to_csv(records, filepath)` → CSV exports of raw records and aggregate summary

Run it directly:

```bash
python feedback_analyzer.py
```

### 2. Log File Analyzer with Alerting (`log_analyzer.py`)

Parses application log lines like:

```
2026-08-23 10:15:32|ERROR|api.orders|Timeout connecting to database
```

**Features**

- `parse_logs(lines)` → list of dicts (`timestamp` as `datetime`, `level`, `module`, `message`)
- `count_errors_by_module(records)` → `Counter`-based error tally per module
- `identify_alert_modules(counts, threshold)` → modules whose error count exceeds the threshold (default `>2`)
- `sample_error_messages(records, module, limit)` → example error messages per flagged module
- `generate_alert_report(records, threshold)` → total logs processed, level breakdown, per-module error counts, and flagged alerts with sample messages
- `filter_by_time_window(records, hours=..., since=...)` → restrict analysis to a recent window (last hour/day, etc.)
- `export_alerts_to_json(records, filepath, threshold)` → machine-readable JSON payload (module, count, sample messages, severity) ready to hand to a Slack webhook or PagerDuty integration

Run it directly:

```bash
python log_analyzer.py
```

## Project layout

```
day23-mixed-data-structures/
├── README.md
├── feedback_analyzer.py
├── log_analyzer.py
├── tests/
│   ├── __init__.py
│   ├── test_feedback_analyzer.py
│   └── test_log_analyzer.py
├── data/
│   ├── sample_feedback.txt
│   └── sample_logs.txt
└── requirements.txt
```

## Running tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## Design notes

- Both parsers are **defensive**: malformed lines are skipped with a
  printed warning rather than raising, so one bad row in a large log/feedback
  dump doesn't take down the whole analysis.
- Aggregation uses plain dicts / `collections.Counter` rather than external
  data libraries, keeping the tools dependency-free (only `pytest` is needed,
  and only for running tests).
- Report generation is separated from aggregation so the same summary data
  could be reused for a CSV/JSON export, a Slack message, or a CLI printout.

## Possible next steps

- Add a small CLI (`argparse`) so each script can take a file path and
  threshold/time-window as command-line flags instead of hardcoded sample data
- Add a `order_processor.py` companion module (referenced in some course
  outlines) if a third parsing exercise is needed
- Swap the flat-file input for a real log stream (e.g. tailing a file) for
  the alerting module to run continuously
