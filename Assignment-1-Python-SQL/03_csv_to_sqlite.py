"""Problem 3: Import validated user records from CSV into SQLite.

Features:
- Reads CSV files with Python's built-in ``csv`` module (UTF-8 / BOM safe)
- Normalizes names and email addresses and strictly validates email syntax
- Uses explicit SQLite transactions, parameterized SQL, and batch insertion
- Prevents duplicate emails both inside the CSV batch and across runs
- Exports rejected/invalid rows to a separate CSV without losing data
"""

from __future__ import annotations

import argparse
import csv
import logging
import re
import sqlite3
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CSV_PATH = BASE_DIR / "sample_users.csv"
DEFAULT_DB_PATH = BASE_DIR / "database" / "users.db"
DEFAULT_INVALID_CSV_PATH = BASE_DIR / "invalid_users.csv"
DEFAULT_BATCH_SIZE = 100

# Practical RFC-aligned email pattern enforcing valid local/domain labels and >= 2-letter TLD.
EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*"
    r"\.[A-Za-z]{2,}$"
)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("csv_to_sqlite")
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = configure_logging()


@dataclass(frozen=True, slots=True)
class ImportSummary:
    """Audit summary of a CSV-to-SQLite import run."""

    total_rows: int
    inserted: int
    skipped_duplicates: int
    invalid_records: int
    invalid_csv_path: str | None


def normalize_name(raw_name: str | None) -> str:
    """Strip surrounding whitespace and collapse repeated internal spaces."""
    if not isinstance(raw_name, str):
        return ""
    return " ".join(raw_name.split())


def normalize_email(raw_email: str | None) -> str:
    """Normalize an email address for storage and duplicate detection."""
    if not isinstance(raw_email, str):
        return ""
    return raw_email.strip().lower()


def validate_email(email: str) -> tuple[bool, str | None]:
    """Validate a normalized email address against structural and format rules."""
    if not email:
        return False, "missing_email"
    if len(email) > 254:
        return False, "email_too_long"
    if any(ch.isspace() for ch in email):
        return False, "email_contains_whitespace"
    if email.count("@") != 1:
        return False, "invalid_at_symbol_count"

    local_part, domain_part = email.split("@", 1)
    if not local_part or len(local_part) > 64:
        return False, "invalid_local_part_length"
    if local_part.startswith(".") or local_part.endswith(".") or ".." in local_part:
        return False, "invalid_local_part_dots"
    if ".." in domain_part:
        return False, "consecutive_dots_in_domain"
    if not EMAIL_PATTERN.match(email):
        return False, "invalid_email_format"

    return True, None


def initialize_users_db(db_path: Path | str = DEFAULT_DB_PATH) -> Path:
    """Create the SQLite database (if needed) and initialize the ``users`` table."""
    resolved_path = Path(db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(str(resolved_path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL CHECK(length(trim(name)) > 0),
                email TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            );
            """
        )
    return resolved_path


def _write_invalid_records(
    invalid_records: list[dict[str, Any]],
    invalid_csv_path: Path,
) -> None:
    invalid_csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["row_number", "raw_name", "raw_email", "reason"]
    with invalid_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(invalid_records)


def _flush_batch(
    conn: sqlite3.Connection,
    batch: list[tuple[str, str, str]],
) -> tuple[int, int]:
    """Insert a batch of rows and return ``(inserted_count, duplicate_count)``."""
    if not batch:
        return 0, 0
    before = conn.total_changes
    conn.executemany(
        """
        INSERT OR IGNORE INTO users (name, email, created_at)
        VALUES (?, ?, ?);
        """,
        batch,
    )
    inserted = conn.total_changes - before
    duplicates = len(batch) - inserted
    return inserted, duplicates


def import_users_from_csv(
    csv_path: Path | str = DEFAULT_CSV_PATH,
    db_path: Path | str = DEFAULT_DB_PATH,
    invalid_csv_path: Path | str = DEFAULT_INVALID_CSV_PATH,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> ImportSummary:
    """Read users from CSV, validate, batch-insert valid rows, and export invalid rows."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    source_path = Path(csv_path)
    if not source_path.exists():
        raise FileNotFoundError(f"Input CSV file not found: {source_path}")

    resolved_db = initialize_users_db(db_path)
    resolved_invalid_csv = Path(invalid_csv_path)

    total_rows = 0
    inserted_total = 0
    skipped_duplicates = 0
    invalid_records: list[dict[str, Any]] = []
    seen_emails_in_file: set[str] = set()
    batch: list[tuple[str, str, str]] = []
    now_iso = datetime.now(UTC).isoformat()

    with source_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            logger.warning("CSV file is empty (no header row): %s", source_path)
            _write_invalid_records([], resolved_invalid_csv)
            return ImportSummary(
                total_rows=0,
                inserted=0,
                skipped_duplicates=0,
                invalid_records=0,
                invalid_csv_path=str(resolved_invalid_csv),
            )

        normalized_headers = {h.strip().lower(): h for h in reader.fieldnames if h is not None}
        if "name" not in normalized_headers or "email" not in normalized_headers:
            raise ValueError(
                f"CSV must contain 'name' and 'email' columns. Found: {reader.fieldnames}"
            )

        name_col = normalized_headers["name"]
        email_col = normalized_headers["email"]

        with sqlite3.connect(str(resolved_db)) as conn:
            conn.execute("BEGIN;")
            try:
                for row_number, row in enumerate(reader, start=2):
                    total_rows += 1
                    raw_name = row.get(name_col) or ""
                    raw_email = row.get(email_col) or ""

                    name = normalize_name(raw_name)
                    email = normalize_email(raw_email)

                    if not name:
                        invalid_records.append(
                            {
                                "row_number": row_number,
                                "raw_name": raw_name,
                                "raw_email": raw_email,
                                "reason": "missing_name",
                            }
                        )
                        continue

                    is_valid, email_error = validate_email(email)
                    if not is_valid:
                        invalid_records.append(
                            {
                                "row_number": row_number,
                                "raw_name": raw_name,
                                "raw_email": raw_email,
                                "reason": email_error or "invalid_email",
                            }
                        )
                        continue

                    if email in seen_emails_in_file:
                        skipped_duplicates += 1
                        continue
                    seen_emails_in_file.add(email)

                    batch.append((name, email, now_iso))
                    if len(batch) >= batch_size:
                        ins, dup = _flush_batch(conn, batch)
                        inserted_total += ins
                        skipped_duplicates += dup
                        batch.clear()

                if batch:
                    ins, dup = _flush_batch(conn, batch)
                    inserted_total += ins
                    skipped_duplicates += dup
                    batch.clear()

                conn.commit()
            except Exception:
                conn.rollback()
                raise

    _write_invalid_records(invalid_records, resolved_invalid_csv)
    summary = ImportSummary(
        total_rows=total_rows,
        inserted=inserted_total,
        skipped_duplicates=skipped_duplicates,
        invalid_records=len(invalid_records),
        invalid_csv_path=str(resolved_invalid_csv),
    )
    logger.info(
        "CSV import completed: total=%d inserted=%d duplicates=%d invalid=%d",
        summary.total_rows,
        summary.inserted,
        summary.skipped_duplicates,
        summary.invalid_records,
    )
    return summary


def get_users(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Fetch all persisted user records ordered by ID."""
    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY id ASC;"
        ).fetchall()
    return [dict(row) for row in rows]


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import validated users from CSV into SQLite.")
    parser.add_argument("--csv-path", type=Path, default=DEFAULT_CSV_PATH)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--invalid-csv-path", type=Path, default=DEFAULT_INVALID_CSV_PATH)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for CSV-to-SQLite user import."""
    args = _parse_args(argv)
    try:
        summary = import_users_from_csv(
            csv_path=args.csv_path,
            db_path=args.db_path,
            invalid_csv_path=args.invalid_csv_path,
            batch_size=args.batch_size,
        )
    except (FileNotFoundError, ValueError, sqlite3.Error) as exc:
        logger.error("CSV import failed: %s", exc)
        return 1

    print("\nCSV Import Summary:")
    print(f"  Total Rows          : {summary.total_rows}")
    print(f"  Successfully Inserted: {summary.inserted}")
    print(f"  Skipped Duplicates  : {summary.skipped_duplicates}")
    print(f"  Invalid Records     : {summary.invalid_records}")
    print(f"  Database Path       : {args.db_path}")
    print(f"  Invalid Rows Export : {summary.invalid_csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
