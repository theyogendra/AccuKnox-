"""Problem 1: Fetch book records from the Open Library REST API and store them in SQLite.

Features:
- Paginated REST retrieval with request timeouts and structured error handling
- Record validation and normalization for missing/invalid JSON fields
- Parameterized SQLite CRUD operations with UNIQUE external ID and UPSERT
- Structured JSON logging and readable ASCII table output
"""

from __future__ import annotations

import argparse
import json
import logging
import sqlite3
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

OPEN_LIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"
DEFAULT_DB_PATH = Path(__file__).resolve().parent / "database" / "books.db"
DEFAULT_TIMEOUT_SECONDS = 10.0


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "context"):
            payload["context"] = record.context
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure structured JSON logging once for this module."""
    logger = logging.getLogger("api_books")
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = configure_logging()


@dataclass(frozen=True, slots=True)
class BookRecord:
    """Normalized book record persisted to SQLite."""

    external_id: str
    title: str
    author: str
    publication_year: int | None


@dataclass(frozen=True, slots=True)
class SaveResult:
    """Summary counts from saving a batch of book records."""

    inserted: int
    updated: int
    skipped: int


class APIFetchError(RuntimeError):
    """Raised when fetching book records from the remote API fails."""


def fetch_books(
    query: str = "python",
    limit: int = 20,
    max_pages: int = 1,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    api_url: str = OPEN_LIBRARY_SEARCH_URL,
    session: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Fetch raw book documents from the Open Library Search API with pagination.

    Args:
        query: Search query string sent as ``q``.
        limit: Number of results requested per page (must be >= 1).
        max_pages: Maximum number of pages to retrieve (must be >= 1).
        timeout: HTTP request timeout in seconds.
        api_url: Open Library search endpoint URL.
        session: Optional reusable ``requests.Session`` (useful for testing/pooling).

    Returns:
        List of raw book document dictionaries from the ``docs`` field.

    Raises:
        ValueError: If arguments are out of valid bounds.
        APIFetchError: On network failure, non-2xx HTTP status, or malformed JSON.
    """
    if not query or not query.strip():
        raise ValueError("Search query must not be empty.")
    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100.")
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1.")
    if timeout <= 0:
        raise ValueError("timeout must be positive.")

    http_client = session or requests.Session()
    collected_docs: list[dict[str, Any]] = []
    headers = {"User-Agent": "AccuKnox-Assignment-BookFetcher/1.0"}

    for page in range(max_pages):
        offset = page * limit
        params: dict[str, str | int] = {
            "q": query.strip(),
            "limit": limit,
            "offset": offset,
        }
        try:
            response = http_client.get(
                api_url,
                params=params,
                headers=headers,
                timeout=timeout,
            )
            response.raise_for_status()
        except requests.exceptions.Timeout as exc:
            logger.error(
                "API request timed out",
                extra={"context": {"url": api_url, "page": page + 1, "timeout": timeout}},
            )
            raise APIFetchError(f"Request timed out after {timeout}s for page {page + 1}.") from exc
        except requests.exceptions.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else "unknown"
            logger.error(
                "API returned HTTP error",
                extra={"context": {"url": api_url, "page": page + 1, "status_code": status_code}},
            )
            raise APIFetchError(f"HTTP error {status_code} while fetching page {page + 1}.") from exc
        except requests.exceptions.RequestException as exc:
            logger.error(
                "API request failed",
                extra={"context": {"url": api_url, "page": page + 1, "error": str(exc)}},
            )
            raise APIFetchError(f"Network error while fetching page {page + 1}: {exc}") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            logger.error(
                "API response was not valid JSON",
                extra={"context": {"url": api_url, "page": page + 1}},
            )
            raise APIFetchError(f"Invalid JSON payload on page {page + 1}.") from exc

        if not isinstance(payload, dict):
            raise APIFetchError(f"Expected JSON object on page {page + 1}, got {type(payload).__name__}.")

        docs = payload.get("docs")
        if not isinstance(docs, list):
            raise APIFetchError(f"Missing or invalid 'docs' list on page {page + 1}.")

        collected_docs.extend(item for item in docs if isinstance(item, dict))
        logger.info(
            "Fetched API page",
            extra={
                "context": {
                    "page": page + 1,
                    "offset": offset,
                    "returned_count": len(docs),
                    "total_collected": len(collected_docs),
                }
            },
        )

        # Stop early when fewer items than requested are returned or API total is reached.
        num_found = payload.get("numFound")
        if len(docs) < limit or (isinstance(num_found, int) and offset + len(docs) >= num_found):
            break

    return collected_docs


def validate_book(raw_book: dict[str, Any]) -> BookRecord | None:
    """Validate and normalize a raw Open Library book document.

    Returns ``None`` if mandatory fields (``external_id`` or ``title``) are missing
    or malformed. Missing author defaults to ``"Unknown Author"`` and invalid
    publication years are normalized to ``None`` rather than failing the whole record.
    """
    if not isinstance(raw_book, dict):
        return None

    external_id_raw = raw_book.get("key") or raw_book.get("external_id")
    if not isinstance(external_id_raw, str) or not external_id_raw.strip():
        return None
    external_id = external_id_raw.strip()

    title_raw = raw_book.get("title")
    if not isinstance(title_raw, str) or not title_raw.strip():
        return None
    title = " ".join(title_raw.split())

    author_raw = raw_book.get("author_name") or raw_book.get("author")
    if isinstance(author_raw, list):
        valid_authors = [" ".join(a.split()) for a in author_raw if isinstance(a, str) and a.strip()]
        author = ", ".join(valid_authors) if valid_authors else "Unknown Author"
    elif isinstance(author_raw, str) and author_raw.strip():
        author = " ".join(author_raw.split())
    else:
        author = "Unknown Author"

    year_raw = raw_book.get("first_publish_year", raw_book.get("publication_year"))
    publication_year: int | None = None
    max_allowed_year = datetime.now(UTC).year + 1
    if isinstance(year_raw, int) and not isinstance(year_raw, bool):
        if 1 <= year_raw <= max_allowed_year:
            publication_year = year_raw
    elif isinstance(year_raw, str) and year_raw.strip().isdigit():
        parsed_year = int(year_raw.strip())
        if 1 <= parsed_year <= max_allowed_year:
            publication_year = parsed_year

    return BookRecord(
        external_id=external_id,
        title=title,
        author=author,
        publication_year=publication_year,
    )


def _connect(db_path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def initialize_database(db_path: Path | str = DEFAULT_DB_PATH) -> Path:
    """Create the SQLite database file (if needed) and initialize the ``books`` table."""
    resolved_path = Path(db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)

    with _connect(resolved_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL CHECK(length(trim(title)) > 0),
                author TEXT NOT NULL CHECK(length(trim(author)) > 0),
                publication_year INTEGER CHECK(publication_year IS NULL OR publication_year > 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_books_title ON books(title);"
        )

    logger.info("Initialized SQLite database", extra={"context": {"db_path": str(resolved_path)}})
    return resolved_path


def save_books(
    db_path: Path | str,
    books: list[BookRecord | dict[str, Any]],
) -> SaveResult:
    """Insert or update book records atomically using parameterized UPSERT queries."""
    inserted = 0
    updated = 0
    skipped = 0
    now_iso = datetime.now(UTC).isoformat()

    with _connect(db_path) as conn:
        for item in books:
            record = item if isinstance(item, BookRecord) else validate_book(item)
            if record is None:
                skipped += 1
                continue

            existing = conn.execute(
                "SELECT title, author, publication_year FROM books WHERE external_id = ?;",
                (record.external_id,),
            ).fetchone()

            if existing is None:
                conn.execute(
                    """
                    INSERT INTO books (external_id, title, author, publication_year, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        record.external_id,
                        record.title,
                        record.author,
                        record.publication_year,
                        now_iso,
                        now_iso,
                    ),
                )
                inserted += 1
            else:
                conn.execute(
                    """
                    INSERT INTO books (external_id, title, author, publication_year, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(external_id) DO UPDATE SET
                        title = excluded.title,
                        author = excluded.author,
                        publication_year = excluded.publication_year,
                        updated_at = excluded.updated_at;
                    """,
                    (
                        record.external_id,
                        record.title,
                        record.author,
                        record.publication_year,
                        now_iso,
                        now_iso,
                    ),
                )
                updated += 1

    result = SaveResult(inserted=inserted, updated=updated, skipped=skipped)
    logger.info("Saved books to SQLite", extra={"context": asdict(result)})
    return result


def get_books(
    db_path: Path | str,
    limit: int | None = None,
    search_title: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve stored books ordered by ID using parameterized queries."""
    clauses: list[str] = []
    params: list[Any] = []

    if search_title and search_title.strip():
        clauses.append("LOWER(title) LIKE ?")
        params.append(f"%{search_title.strip().lower()}%")

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    limit_sql = ""
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be at least 1.")
        limit_sql = " LIMIT ?"
        params.append(limit)

    query = (
        "SELECT id, external_id, title, author, publication_year, created_at, updated_at "
        f"FROM books{where_sql} ORDER BY id ASC{limit_sql};"
    )

    with _connect(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()

    return [dict(row) for row in rows]


def update_book(
    db_path: Path | str,
    external_id: str,
    *,
    title: str | None = None,
    author: str | None = None,
    publication_year: int | None = None,
    clear_year: bool = False,
) -> bool:
    """Update fields of an existing book identified by ``external_id``.

    Returns ``True`` if a matching row was updated, ``False`` otherwise.
    """
    if not external_id or not external_id.strip():
        raise ValueError("external_id must not be empty.")

    updates: list[str] = []
    params: list[Any] = []

    if title is not None:
        cleaned_title = " ".join(title.split())
        if not cleaned_title:
            raise ValueError("title must not be empty.")
        updates.append("title = ?")
        params.append(cleaned_title)

    if author is not None:
        cleaned_author = " ".join(author.split())
        if not cleaned_author:
            raise ValueError("author must not be empty.")
        updates.append("author = ?")
        params.append(cleaned_author)

    if clear_year:
        updates.append("publication_year = NULL")
    elif publication_year is not None:
        max_allowed_year = datetime.now(UTC).year + 1
        if isinstance(publication_year, bool) or not (1 <= publication_year <= max_allowed_year):
            raise ValueError(f"publication_year must be between 1 and {max_allowed_year}.")
        updates.append("publication_year = ?")
        params.append(publication_year)

    if not updates:
        raise ValueError("At least one field must be provided for update.")

    updates.append("updated_at = ?")
    params.append(datetime.now(UTC).isoformat())
    params.append(external_id.strip())

    sql = f"UPDATE books SET {', '.join(updates)} WHERE external_id = ?;"
    with _connect(db_path) as conn:
        cursor = conn.execute(sql, tuple(params))
        return cursor.rowcount > 0


def delete_book(db_path: Path | str, external_id: str) -> bool:
    """Delete a book record by ``external_id``. Returns ``True`` if deleted."""
    if not external_id or not external_id.strip():
        raise ValueError("external_id must not be empty.")

    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM books WHERE external_id = ?;", (external_id.strip(),))
        return cursor.rowcount > 0


def _truncate(value: str, max_len: int) -> str:
    return value if len(value) <= max_len else f"{value[: max_len - 3]}..."


def format_books_table(books: list[dict[str, Any]]) -> str:
    """Format book records as a readable ASCII table."""
    if not books:
        return "No books found in database."

    headers = ("ID", "External ID", "Title", "Author", "Year")
    rows = [
        (
            str(b.get("id", "")),
            _truncate(str(b.get("external_id", "")), 22),
            _truncate(str(b.get("title", "")), 38),
            _truncate(str(b.get("author", "")), 28),
            str(b["publication_year"]) if b.get("publication_year") is not None else "N/A",
        )
        for b in books
    ]

    widths = [
        max(len(headers[i]), *(len(r[i]) for r in rows))
        for i in range(len(headers))
    ]
    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    header_line = "| " + " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))) + " |"
    data_lines = [
        "| " + " | ".join(row[i].ljust(widths[i]) for i in range(len(row))) + " |"
        for row in rows
    ]
    return "\n".join([border, header_line, border, *data_lines, border])


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch books from the Open Library API and persist them in SQLite."
    )
    parser.add_argument("--query", default="python", help="Search query for Open Library API.")
    parser.add_argument("--limit", type=int, default=20, help="Results per page (1-100).")
    parser.add_argument("--max-pages", type=int, default=1, help="Maximum pages to fetch.")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS, help="Request timeout (s).")
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH, help="Path to SQLite database.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: fetch, validate, store, and display books."""
    args = _parse_args(argv)
    db_path = initialize_database(args.db_path)

    try:
        raw_books = fetch_books(
            query=args.query,
            limit=args.limit,
            max_pages=args.max_pages,
            timeout=args.timeout,
        )
    except (APIFetchError, ValueError) as exc:
        logger.error("Failed to fetch books", extra={"context": {"error": str(exc)}})
        return 1

    validated_books: list[BookRecord] = []
    invalid_count = 0
    for raw in raw_books:
        record = validate_book(raw)
        if record is None:
            invalid_count += 1
        else:
            validated_books.append(record)

    save_result = save_books(db_path, validated_books)
    stored_books = get_books(db_path)

    print("\nStored Books:")
    print(format_books_table(stored_books))
    print(
        f"\nSummary: fetched={len(raw_books)}, valid={len(validated_books)}, "
        f"invalid={invalid_count}, inserted={save_result.inserted}, "
        f"updated={save_result.updated}, total_in_db={len(stored_books)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
