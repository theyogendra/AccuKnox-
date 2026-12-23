# Assumptions

This document records explicit assumptions made while building this repository so reviewers can evaluate decisions transparently.

## Assignment 1 – Python and SQL

1. **Open Library API (`01_api_books.py`):**
   - Uses `https://openlibrary.org/search.json` with `q`, `limit`, and `offset` query parameters for pagination.
   - `key` (e.g., `/works/OL12345W`) is treated as the stable unique external identifier.
   - Records missing `author_name` default to `"Unknown Author"` instead of being dropped; missing `key` or `title` causes the record to be rejected as invalid.
   - Automated tests mock HTTP responses so CI/local testing never depends on external network availability or Open Library uptime.

2. **Student Test Scores (`02_student_scores.py`):**
   - **Data source disclosure:** Because there is no stable, unauthenticated public REST API for student test scores, `sample_scores.json` is provided as clearly labeled **synthetic local mock data** (`LOCAL_MOCK_DATA`) for deterministic execution.
   - The script also supports `--api-url <URL>` to ingest live JSON API responses formatted either as a list of student objects or `{"students": [...]}`.
   - Valid scores lie in `[0.0, 100.0]`. Booleans, `NaN`, `Infinity`, nulls, and out-of-range values are rejected and tracked as invalid records.
   - Duplicate detection uses normalized `student_id` when present, otherwise case-insensitive `name`, keeping the first valid entry.

3. **CSV-to-SQLite Import (`03_csv_to_sqlite.py`):**
   - Expects CSV headers containing `name` and `email` (case-insensitive, whitespace-trimmed).
   - Email validation enforces practical RFC-aligned syntax (single `@`, valid local/domain length, no whitespace, no leading/trailing/consecutive dots, TLD >= 2 letters). It verifies *format*, not mailbox deliverability.
   - Emails are normalized via `strip().lower()`; duplicates within the same CSV or already stored in SQLite are counted as skipped duplicates and never silently overwrite existing users.
   - Invalid rows are preserved in `invalid_users.csv` with exact 1-based CSV line numbers and rejection reasons.

## Assignment 2 – AI, LLM, Vector Databases & Security

- The enterprise knowledge-base chatbot architecture is a **hypothetical reference design** built around open-source technologies where practical.
- No live Qdrant cluster or LLM API key is required or committed; code snippets in `vector_database.md` are illustrative integration patterns, while Assignment 1 scripts are directly executable and tested.
- Candidate self-assessment ratings in `Assignment-2-AI-LLM/README.md` are intentionally left as editable placeholders pending candidate verification.

## Assignment 3 – Project Showcase

- Because the candidate's actual prior project details were not supplied, `Assignment-3-Project/` provides honest, editable templates with zero fabricated experience, metrics, or repository URLs.

## Environment Assumptions

- Developed and validated with Python 3.14 on Windows PowerShell.
- `requirements.txt` pins open-source packages (`requests`, `pandas`, `matplotlib`, `pytest`, `ruff`) compatible with Python 3.11+.
- `git` was not on the default system PATH in the generation environment; GitHub publication commands are provided for execution after installing or locating Git.
