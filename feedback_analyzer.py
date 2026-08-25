"""
feedback_analyzer.py
=====================
Customer Feedback Analyzer

Parses pipe-delimited customer feedback lines, aggregates them by
sentiment, computes average ratings, extracts keywords, and produces
a human-readable summary report (with optional CSV export).

Line format:
    FEEDBACK_ID|EMAIL|SENTIMENT|COMMENT|RATING

Example:
    FB001|alice@example.com|Positive|Great product, love the UI|5
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path
from typing import Iterable

# Common English stopwords to exclude from keyword extraction.
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "is", "it", "to", "of", "for",
    "in", "on", "with", "i", "we", "you", "this", "that", "was", "are",
    "be", "as", "at", "so", "if", "not", "have", "has", "had", "very",
    "too", "my", "me", "our", "us", "than", "then", "just", "more",
}

VALID_SENTIMENTS = {"Positive", "Negative", "Neutral"}


# ---------------------------------------------------------------------------
# 1. Parsing
# ---------------------------------------------------------------------------
def parse_feedback(lines: Iterable[str]) -> list[dict]:
    """
    Parse raw pipe-delimited feedback lines into a list of dicts.

    Each dict has keys: id, email, sentiment, comment, rating (int).
    Malformed lines (wrong field count, bad rating, unknown sentiment)
    are skipped and reported to stdout instead of raising, so a single
    bad row doesn't kill the whole batch.
    """
    records = []
    for lineno, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            continue

        parts = line.split("|")
        if len(parts) != 5:
            print(f"[parse_feedback] Skipping malformed line {lineno}: {raw!r}")
            continue

        fb_id, email, sentiment, comment, rating_str = (p.strip() for p in parts)

        if sentiment not in VALID_SENTIMENTS:
            print(f"[parse_feedback] Skipping line {lineno}: unknown sentiment {sentiment!r}")
            continue

        try:
            rating = int(rating_str)
        except ValueError:
            print(f"[parse_feedback] Skipping line {lineno}: invalid rating {rating_str!r}")
            continue

        records.append(
            {
                "id": fb_id,
                "email": email,
                "sentiment": sentiment,
                "comment": comment,
                "rating": rating,
            }
        )

    return records


# ---------------------------------------------------------------------------
# 2. Aggregation
# ---------------------------------------------------------------------------
def analyze_sentiment(records: list[dict]) -> dict:
    """
    Aggregate feedback records by sentiment.

    Returns a dict keyed by sentiment, each value a dict with:
        count          -> number of feedback entries
        total_rating   -> sum of ratings
        average_rating -> mean rating, rounded to 2 dp
        comments       -> list of comments for that sentiment
    """
    summary: dict[str, dict] = {
        s: {"count": 0, "total_rating": 0, "average_rating": 0.0, "comments": []}
        for s in VALID_SENTIMENTS
    }

    for r in records:
        bucket = summary[r["sentiment"]]
        bucket["count"] += 1
        bucket["total_rating"] += r["rating"]
        bucket["comments"].append(r["comment"])

    for bucket in summary.values():
        if bucket["count"] > 0:
            bucket["average_rating"] = round(bucket["total_rating"] / bucket["count"], 2)

    return summary


# ---------------------------------------------------------------------------
# Improvement: keyword extraction
# ---------------------------------------------------------------------------
def extract_keywords(records: list[dict], sentiment: str, top_n: int = 5) -> list[tuple[str, int]]:
    """
    Return the top_n most common words (excluding stopwords) used in
    comments for a given sentiment.
    """
    words = []
    for r in records:
        if r["sentiment"] != sentiment:
            continue
        tokens = re.findall(r"[a-zA-Z']+", r["comment"].lower())
        words.extend(t for t in tokens if t not in STOPWORDS and len(t) > 2)

    return Counter(words).most_common(top_n)


# ---------------------------------------------------------------------------
# 3. Reporting
# ---------------------------------------------------------------------------
def generate_feedback_report(records: list[dict]) -> str:
    """Build a formatted, multi-section plain-text summary report."""
    if not records:
        return "No feedback records to report."

    summary = analyze_sentiment(records)
    total = len(records)
    overall_avg = round(sum(r["rating"] for r in records) / total, 2)

    lines = []
    lines.append("=" * 50)
    lines.append("CUSTOMER FEEDBACK SUMMARY REPORT")
    lines.append("=" * 50)
    lines.append(f"Total feedback entries: {total}")
    lines.append(f"Overall average rating: {overall_avg}/5")
    lines.append("")

    lines.append("-" * 50)
    lines.append("BREAKDOWN BY SENTIMENT")
    lines.append("-" * 50)
    for sentiment in ("Positive", "Neutral", "Negative"):
        data = summary[sentiment]
        pct = round((data["count"] / total) * 100, 1) if total else 0
        lines.append(f"{sentiment:<10} | Count: {data['count']:<3} "
                      f"({pct}%) | Avg rating: {data['average_rating']}/5")

    lines.append("")
    lines.append("-" * 50)
    lines.append("TOP KEYWORDS")
    lines.append("-" * 50)
    for sentiment in ("Positive", "Negative"):
        keywords = extract_keywords(records, sentiment)
        kw_str = ", ".join(f"{w} ({c})" for w, c in keywords) if keywords else "n/a"
        lines.append(f"{sentiment}: {kw_str}")

    lines.append("=" * 50)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Improvement: CSV export
# ---------------------------------------------------------------------------
def export_report_to_csv(records: list[dict], filepath: str) -> None:
    """Export the raw parsed feedback records to a CSV file."""
    fieldnames = ["id", "email", "sentiment", "comment", "rating"]
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def export_summary_to_csv(records: list[dict], filepath: str) -> None:
    """Export the per-sentiment aggregate summary to a CSV file."""
    summary = analyze_sentiment(records)
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["sentiment", "count", "average_rating"])
        for sentiment, data in summary.items():
            writer.writerow([sentiment, data["count"], data["average_rating"]])


# ---------------------------------------------------------------------------
# 4. Manual test / demo entry point
# ---------------------------------------------------------------------------
def _load_sample_lines() -> list[str]:
    sample_path = Path(__file__).parent / "data" / "sample_feedback.txt"
    if sample_path.exists():
        return sample_path.read_text(encoding="utf-8").splitlines()
    # Fallback inline sample if data file is missing.
    return [
        "FB001|alice@example.com|Positive|Great product, love the UI|5",
        "FB002|bob@example.com|Negative|Too expensive, missing features|2",
        "FB003|carol@example.com|Positive|Fast support, helpful team|4",
    ]


if __name__ == "__main__":
    raw_lines = _load_sample_lines()
    parsed = parse_feedback(raw_lines)
    print(generate_feedback_report(parsed))

    export_report_to_csv(parsed, "data/feedback_records_export.csv")
    export_summary_to_csv(parsed, "data/feedback_summary_export.csv")
    print("\nCSV exports written to data/feedback_records_export.csv "
          "and data/feedback_summary_export.csv")
