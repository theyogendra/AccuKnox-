"""Problem 2: Fetch student test scores, compute statistics, and generate a bar chart.

Data Source Disclosure:
    By default, this script reads ``sample_scores.json``, which contains synthetic
    LOCAL MOCK DATA for deterministic offline execution because there is no stable,
    unauthenticated public REST API for student test scores. You can pass
    ``--api-url <URL>`` to fetch live JSON data from an HTTP API endpoint returning
    either a list of student objects or an object with a ``students`` list.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sqlite3
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # Non-interactive backend for headless/CLI environments.
import matplotlib.pyplot as plt
import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_MOCK_FILE = BASE_DIR / "sample_scores.json"
DEFAULT_CHART_PATH = BASE_DIR / "charts" / "student_scores.png"
DEFAULT_CSV_PATH = BASE_DIR / "charts" / "processed_student_scores.csv"
DEFAULT_DB_PATH = BASE_DIR / "database" / "student_scores.db"
DEFAULT_TIMEOUT_SECONDS = 10.0
MIN_SCORE = 0.0
MAX_SCORE = 100.0


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("student_scores")
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = configure_logging()


class ScoreDataError(RuntimeError):
    """Raised when score data cannot be retrieved or contains no valid records."""


@dataclass(frozen=True, slots=True)
class ScoreStatistics:
    """Summary statistics computed across valid unique student scores."""

    count: int
    average: float
    highest: float
    lowest: float
    median: float
    duplicates_removed: int
    invalid_records: int


@dataclass(frozen=True, slots=True)
class ProcessingReport:
    """Output bundle from validating and aggregating raw student score records."""

    dataframe: pd.DataFrame
    statistics: ScoreStatistics
    invalid_rows: list[dict[str, Any]]
    duplicate_rows: list[dict[str, Any]]
    source_label: str


def fetch_scores_from_api(
    api_url: str,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    session: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Fetch student score records from a REST API endpoint."""
    if not api_url or not api_url.strip():
        raise ValueError("api_url must not be empty.")
    if timeout <= 0:
        raise ValueError("timeout must be positive.")

    http_client = session or requests.Session()
    try:
        response = http_client.get(api_url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.exceptions.RequestException as exc:
        raise ScoreDataError(f"Failed to fetch student scores from {api_url}: {exc}") from exc
    except ValueError as exc:
        raise ScoreDataError(f"API returned invalid JSON from {api_url}.") from exc

    return _extract_student_list(payload)


def load_mock_scores(json_path: Path | str = DEFAULT_MOCK_FILE) -> list[dict[str, Any]]:
    """Load synthetic student score data from a local JSON file."""
    path = Path(json_path)
    if not path.exists():
        raise ScoreDataError(f"Mock data file not found: {path}")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ScoreDataError(f"Failed to parse mock JSON file {path}: {exc}") from exc

    return _extract_student_list(payload)


def _extract_student_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict) and isinstance(payload.get("students"), list):
        return [item for item in payload["students"] if isinstance(item, dict)]
    raise ScoreDataError("Expected JSON list of student objects or an object with a 'students' list.")


def _parse_valid_score(raw_score: Any) -> tuple[float | None, str | None]:
    if raw_score is None:
        return None, "missing_score"
    if isinstance(raw_score, bool):
        return None, "boolean_not_valid_score"
    try:
        score = float(raw_score)
    except (TypeError, ValueError):
        return None, "non_numeric_score"

    if not math.isfinite(score):
        return None, "non_finite_score"
    if not (MIN_SCORE <= score <= MAX_SCORE):
        return None, f"score_out_of_range({MIN_SCORE}-{MAX_SCORE})"
    return round(score, 2), None


def process_scores(
    raw_records: list[dict[str, Any]],
    source_label: str = "LOCAL_MOCK_DATA",
) -> ProcessingReport:
    """Validate scores, handle missing values, detect duplicates, and compute stats."""
    if not raw_records:
        raise ScoreDataError("Student score dataset is empty.")

    valid_rows: list[dict[str, Any]] = []
    invalid_rows: list[dict[str, Any]] = []
    duplicate_rows: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for idx, record in enumerate(raw_records, start=1):
        if not isinstance(record, dict):
            invalid_rows.append({"index": idx, "reason": "non_object_record", "raw": record})
            continue

        raw_name = record.get("name")
        name = " ".join(raw_name.split()) if isinstance(raw_name, str) else ""
        if not name:
            invalid_rows.append({"index": idx, "reason": "missing_name", "raw": record})
            continue

        raw_id = record.get("student_id")
        student_id = raw_id.strip().upper() if isinstance(raw_id, str) and raw_id.strip() else ""

        score, score_error = _parse_valid_score(record.get("score"))
        if score_error is not None or score is None:
            invalid_rows.append({"index": idx, "reason": score_error, "raw": record})
            continue

        dedup_key = f"id:{student_id}" if student_id else f"name:{name.lower()}"
        if dedup_key in seen_keys:
            duplicate_rows.append(
                {
                    "index": idx,
                    "student_id": student_id or None,
                    "name": name,
                    "score": score,
                    "reason": "duplicate_student_record",
                }
            )
            continue

        seen_keys.add(dedup_key)
        valid_rows.append(
            {
                "student_id": student_id or f"AUTO-{idx:03d}",
                "name": name,
                "score": score,
            }
        )

    if not valid_rows:
        raise ScoreDataError("No valid student score records remained after validation.")

    df = pd.DataFrame(valid_rows)
    stats = ScoreStatistics(
        count=int(len(df)),
        average=round(float(df["score"].mean()), 2),
        highest=round(float(df["score"].max()), 2),
        lowest=round(float(df["score"].min()), 2),
        median=round(float(df["score"].median()), 2),
        duplicates_removed=len(duplicate_rows),
        invalid_records=len(invalid_rows),
    )

    return ProcessingReport(
        dataframe=df,
        statistics=stats,
        invalid_rows=invalid_rows,
        duplicate_rows=duplicate_rows,
        source_label=source_label,
    )


def save_scores_to_sqlite(report: ProcessingReport, db_path: Path | str = DEFAULT_DB_PATH) -> int:
    """Optionally persist validated student scores to SQLite using parameterized UPSERT."""
    resolved_path = Path(db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    now_iso = datetime.now(UTC).isoformat()

    with sqlite3.connect(str(resolved_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS student_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                score REAL NOT NULL CHECK(score >= 0 AND score <= 100),
                source_label TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        rows_to_upsert = [
            (row["student_id"], row["name"], float(row["score"]), report.source_label, now_iso)
            for _, row in report.dataframe.iterrows()
        ]
        conn.executemany(
            """
            INSERT INTO student_scores (student_id, name, score, source_label, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                name = excluded.name,
                score = excluded.score,
                source_label = excluded.source_label,
                updated_at = excluded.updated_at;
            """,
            rows_to_upsert,
        )
    return len(rows_to_upsert)


def export_scores_csv(report: ProcessingReport, output_csv: Path | str = DEFAULT_CSV_PATH) -> Path:
    """Export validated student score records and deviation from mean to CSV."""
    output_path = Path(output_csv)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    export_df = report.dataframe.copy()
    export_df["diff_from_average"] = (export_df["score"] - report.statistics.average).round(2)
    export_df.to_csv(output_path, index=False)
    return output_path


def generate_bar_chart(
    report: ProcessingReport,
    output_path: Path | str = DEFAULT_CHART_PATH,
) -> Path:
    """Generate and save a bar chart of student scores with an average reference line."""
    chart_path = Path(output_path)
    chart_path.parent.mkdir(parents=True, exist_ok=True)

    df = report.dataframe.sort_values("score", ascending=False).reset_index(drop=True)
    avg = report.statistics.average

    colors = ["#2A6F97" if score >= avg else "#E07A5F" for score in df["score"]]

    fig, ax = plt.subplots(figsize=(11, 6))
    bars = ax.bar(df["name"], df["score"], color=colors, edgecolor="#1D3557", linewidth=0.6)

    ax.axhline(
        avg,
        color="#D62828",
        linestyle="--",
        linewidth=1.8,
        label=f"Average Score ({avg:.2f})",
    )
    ax.axhline(
        report.statistics.median,
        color="#2B9348",
        linestyle=":",
        linewidth=1.5,
        label=f"Median Score ({report.statistics.median:.2f})",
    )

    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            f"{height:.1f}",
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color="#222222",
        )

    # Legend patches for above/below average bar colors
    from matplotlib.patches import Patch

    handles, labels = ax.get_legend_handles_labels()
    handles.extend(
        [
            Patch(facecolor="#2A6F97", edgecolor="#1D3557", label="At or Above Average"),
            Patch(facecolor="#E07A5F", edgecolor="#1D3557", label="Below Average"),
        ]
    )
    labels.extend(["At or Above Average", "Below Average"])
    ax.legend(handles=handles, labels=labels, loc="lower left", fontsize=8.5, frameon=True)

    ax.set_title(
        f"Student Test Scores Overview [{report.source_label}]",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("Student Name", fontsize=10.5, labelpad=8)
    ax.set_ylabel("Test Score (0-100)", fontsize=10.5, labelpad=8)
    ax.set_ylim(0, min(110, max(100, report.statistics.highest + 10)))
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    plt.xticks(rotation=30, ha="right", fontsize=9)
    fig.tight_layout()

    fig.savefig(chart_path, dpi=150)
    plt.close(fig)
    return chart_path


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze student test scores and generate a bar chart."
    )
    parser.add_argument(
        "--api-url",
        default=None,
        help="Optional live REST API URL. When omitted, reads local mock JSON data.",
    )
    parser.add_argument(
        "--mock-file",
        type=Path,
        default=DEFAULT_MOCK_FILE,
        help="Path to local synthetic mock JSON file.",
    )
    parser.add_argument("--chart-path", type=Path, default=DEFAULT_CHART_PATH)
    parser.add_argument("--csv-path", type=Path, default=DEFAULT_CSV_PATH)
    parser.add_argument("--db-path", type=Path, default=None, help="Optional SQLite DB path to persist scores.")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: load/fetch scores, validate, summarize, export CSV, and plot."""
    args = _parse_args(argv)

    try:
        if args.api_url:
            raw_records = fetch_scores_from_api(args.api_url, timeout=args.timeout)
            source_label = "LIVE_API"
        else:
            logger.info("Using local synthetic mock dataset: %s", args.mock_file)
            raw_records = load_mock_scores(args.mock_file)
            source_label = "LOCAL_MOCK_DATA"

        report = process_scores(raw_records, source_label=source_label)
    except (ScoreDataError, ValueError) as exc:
        logger.error("Score processing failed: %s", exc)
        return 1

    csv_path = export_scores_csv(report, args.csv_path)
    chart_path = generate_bar_chart(report, args.chart_path)

    persisted_count: int | None = None
    if args.db_path is not None:
        persisted_count = save_scores_to_sqlite(report, args.db_path)

    stats = report.statistics
    print(f"\nData Source: {report.source_label}")
    print("\nValidated Student Scores:")
    print(report.dataframe.sort_values("score", ascending=False).to_string(index=False))
    print("\nStatistics:")
    print(f"  Valid Students     : {stats.count}")
    print(f"  Average Score      : {stats.average:.2f}")
    print(f"  Highest Score      : {stats.highest:.2f}")
    print(f"  Lowest Score       : {stats.lowest:.2f}")
    print(f"  Median Score       : {stats.median:.2f}")
    print(f"  Duplicates Skipped : {stats.duplicates_removed}")
    print(f"  Invalid Records    : {stats.invalid_records}")
    print(f"\nSaved CSV  : {csv_path}")
    print(f"Saved Chart: {chart_path}")
    if persisted_count is not None:
        print(f"Saved DB   : {args.db_path} ({persisted_count} rows upserted)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
