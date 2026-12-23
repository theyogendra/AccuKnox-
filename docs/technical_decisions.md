# Technical Decisions

This document explains key engineering choices and trade-offs across the repository.

## 1. SQLite3 Standard Library Over Heavy ORMs (Assignment 1)
- **Decision:** Use Python's built-in `sqlite3` module with explicit parameterized SQL queries (`?` placeholders) and context-managed transactions.
- **Why:** Assignment 1 explicitly tests SQL fundamentals (`UNIQUE`, `CHECK`, `ON CONFLICT ... DO UPDATE`, `INSERT OR IGNORE`, `BEGIN/COMMIT/ROLLBACK`, `executemany`). Direct SQL keeps queries transparent, zero-dependency, and easy to audit for SQL injection safety.

## 2. Explicit UPSERT vs. INSERT OR IGNORE Semantics
- **`01_api_books.py` uses `UPSERT` (`ON CONFLICT(external_id) DO UPDATE`)** because book metadata from an external catalog may be refreshed over time while preserving row identity (`id`, `created_at`).
- **`03_csv_to_sqlite.py` uses `INSERT OR IGNORE`** because user CSV imports should prevent silently overwriting existing user records on duplicate email collisions and should report accurate skipped-duplicate counts via `conn.total_changes`.

## 3. Structured JSON Logging in `01_api_books.py`
- **Decision:** Implement a lightweight `JsonLogFormatter` on top of stdlib `logging`.
- **Why:** Single-line JSON logs integrate naturally with log aggregators (ELK/Loki/CloudWatch) without adding third-party logging dependencies.

## 4. Non-Interactive `matplotlib` Backend (`Agg`)
- **Decision:** Set `matplotlib.use("Agg")` before importing `pyplot`.
- **Why:** Prevents GUI display errors in headless servers, CI runners, and automated `pytest` executions.

## 5. Strict Email Validation Without External Network Calls
- **Decision:** Use deterministic regex + structural checks (`local <= 64`, `total <= 254`, dot placement, whitespace, TLD length).
- **Why:** Fast, offline-safe, predictable, and avoids false dependencies on DNS/SMTP lookups during batch CSV ingestion.

## 6. Offline-Safe Mocked Tests
- **Decision:** Mock `requests.Session` in `test_api_books.py` and `test_student_scores.py`, and use pytest's `tmp_path` fixture for all SQLite databases, CSVs, and generated charts.
- **Why:** Guarantees reproducible, fast, isolated test runs with zero internet dependency and zero repository clutter.

## 7. Qdrant as Primary Vector DB (with `pgvector` Alternative)
- **Decision:** Recommend Qdrant for the hypothetical enterprise permissioned PDF chatbot, while explicitly documenting when PostgreSQL + `pgvector` is superior.
- **Why:** Qdrant's native filterable HNSW, sparse+dense hybrid search, quantization, and straightforward Docker/Kubernetes deployment align directly with per-user ACL enforcement over enterprise documents.

## 8. Deterministic Security Boundaries Over Prompt-Only Guardrails
- **Decision:** Emphasize in `ai_security_considerations.md` that system prompts and low temperature are reliability aids, *not* security boundaries.
- **Why:** Prompt injection cannot be solved by wording alone; confidentiality and authorization must be enforced deterministically in backend auth, pre-retrieval vector filters, scoped tool credentials, and output sanitization.
