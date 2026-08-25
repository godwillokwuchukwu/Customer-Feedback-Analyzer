import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from feedback_analyzer import (
    parse_feedback,
    analyze_sentiment,
    generate_feedback_report,
    extract_keywords,
)

SAMPLE_LINES = [
    "FB001|alice@example.com|Positive|Great product, love the UI|5",
    "FB002|bob@example.com|Negative|Too expensive, missing features|2",
    "FB003|carol@example.com|Positive|Fast support, helpful team|4",
    "FB004|dave@example.com|Neutral|It works as expected|3",
]


def test_parse_feedback_basic():
    records = parse_feedback(SAMPLE_LINES)
    assert len(records) == 4
    assert records[0] == {
        "id": "FB001",
        "email": "alice@example.com",
        "sentiment": "Positive",
        "comment": "Great product, love the UI",
        "rating": 5,
    }


def test_parse_feedback_skips_malformed_lines():
    lines = SAMPLE_LINES + ["this|is|not|valid"]
    records = parse_feedback(lines)
    assert len(records) == 4  # malformed line skipped


def test_parse_feedback_skips_bad_rating():
    lines = ["FB005|x@example.com|Positive|comment text|notanumber"]
    records = parse_feedback(lines)
    assert records == []


def test_parse_feedback_skips_unknown_sentiment():
    lines = ["FB006|x@example.com|Meh|comment text|3"]
    records = parse_feedback(lines)
    assert records == []


def test_analyze_sentiment_counts_and_averages():
    records = parse_feedback(SAMPLE_LINES)
    summary = analyze_sentiment(records)

    assert summary["Positive"]["count"] == 2
    assert summary["Positive"]["average_rating"] == 4.5
    assert summary["Negative"]["count"] == 1
    assert summary["Negative"]["average_rating"] == 2.0
    assert summary["Neutral"]["count"] == 1
    assert summary["Neutral"]["average_rating"] == 3.0


def test_analyze_sentiment_handles_empty():
    summary = analyze_sentiment([])
    for data in summary.values():
        assert data["count"] == 0
        assert data["average_rating"] == 0.0


def test_generate_feedback_report_contains_key_sections():
    records = parse_feedback(SAMPLE_LINES)
    report = generate_feedback_report(records)
    assert "CUSTOMER FEEDBACK SUMMARY REPORT" in report
    assert "BREAKDOWN BY SENTIMENT" in report
    assert "TOP KEYWORDS" in report
    assert "Total feedback entries: 4" in report


def test_generate_feedback_report_empty_input():
    assert generate_feedback_report([]) == "No feedback records to report."


def test_extract_keywords_returns_expected_words():
    records = parse_feedback(SAMPLE_LINES)
    keywords = extract_keywords(records, "Positive", top_n=5)
    words = [w for w, _ in keywords]
    # "great" and "support"/"team"/"fast" should be among common words
    assert any(w in words for w in ("great", "support", "fast", "team"))


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
