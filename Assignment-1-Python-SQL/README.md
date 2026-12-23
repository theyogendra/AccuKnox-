# Assignment 1 – Python and Database Engineering

This folder contains three complete, modular Python programs implementing REST API ingestion, data validation/visualization, and transactional CSV-to-SQLite ETL, along with offline-safe `pytest` test suites.

## Contents

| File | Description |
| :--- | :--- |
| [01_api_books.py](01_api_books.py) | Fetches book records from Open Library Search API with pagination, validates JSON, stores records via SQLite UPSERT CRUD, logs structured JSON, and prints a formatted table. |
| [02_student_scores.py](02_student_scores.py) | Processes student test scores (default: clearly labeled `LOCAL_MOCK_DATA` from `sample_scores.json`, optional `--api-url` for live endpoints), computes summary statistics with `pandas`, exports CSV, optionally saves to SQLite, and generates a bar chart with `matplotlib`. |
| [03_csv_to_sqlite.py](03_csv_to_sqlite.py) | Reads CSV files using Python's `csv` module, normalizes and validates emails, handles duplicates within the batch and across runs, performs batched transactional inserts into SQLite, and exports rejected rows to `invalid_users.csv`. |
| [sample_scores.json](sample_scores.json) | Synthetic local mock dataset used by `02_student_scores.py` for deterministic offline execution. |
| [sample_users.csv](sample_users.csv) | Sample input CSV containing valid, mixed-case, whitespace-padded, duplicate, missing-field, and invalid-email rows. |
| [tests/](tests/) | Automated `pytest` suites using mocked HTTP responses and temporary SQLite databases. |

## Execution

Run from the repository root (`accuknox-ai-security-engineer-assignment`):

```powershell
# Problem 1: Fetch books from Open Library API (requires internet access)
python Assignment-1-Python-SQL/01_api_books.py --query python --limit 20 --max-pages 1

# Problem 2: Process local mock student scores and generate chart + CSV
python Assignment-1-Python-SQL/02_student_scores.py

# Problem 2 (optional): Fetch from a live API endpoint and persist to SQLite
python Assignment-1-Python-SQL/02_student_scores.py --api-url https://your-api.example/scores --db-path Assignment-1-Python-SQL/database/student_scores.db

# Problem 3: Import users from CSV into SQLite
python Assignment-1-Python-SQL/03_csv_to_sqlite.py --csv-path Assignment-1-Python-SQL/sample_users.csv --batch-size 100
```

## Testing

All tests are deterministic and require no external internet access:

```powershell
pytest
ruff check .
```
