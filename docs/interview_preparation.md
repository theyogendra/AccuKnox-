# Interview Preparation Guide

Concise, technically defensible talking points aligned with the code and architecture designs in this repository.

---

## 1. Python & SQL Engineering (Assignment 1)

**Q: How do you prevent SQL injection in Python?**
- Never interpolate user or API values with f-strings or string concatenation into SQL.
- Always pass values via parameterized placeholders (`?` in `sqlite3`, `%s` in `psycopg`).
- Note that identifiers (column/table names) cannot be parameterized, so only allow-list fixed hardcoded names when building dynamic `UPDATE` clauses (as done in `update_book()`).

**Q: Why use `UPSERT` for books but `INSERT OR IGNORE` for users?**
- Books represent synced catalog records keyed by `external_id`, so refreshing metadata cleanly with `ON CONFLICT DO UPDATE` makes ingestion idempotent.
- User CSV imports should avoid silently overwriting existing records when email collisions happen; `INSERT OR IGNORE` keeps existing rows untouched and tracks exact skipped-duplicate counts inside a transaction.

**Q: Why mock API calls in unit tests?**
- Tests must be fast, deterministic, and independent of third-party uptime or rate limits. Mocking `requests.Session` lets us reliably exercise timeout, HTTP 503, malformed JSON, pagination, and empty-response paths every time `pytest` runs.

**Q: Why use `conn.execute("BEGIN;")` and `executemany` in `03_csv_to_sqlite.py`?**
- Batching inside one explicit transaction reduces disk fsync overhead dramatically compared to committing every row individually, and ensures atomicity (if an unexpected DB error occurs mid-import, `rollback()` prevents partial corrupted state).

---

## 2. LLM & RAG Architecture (Assignment 2)

**Q: Why choose RAG over fine-tuning for an enterprise knowledge-base chatbot?**
- Enterprise documents change frequently, require verifiable source citations, and enforce per-user document permissions. RAG updates immediately via re-indexing, grounds answers in exact chunks, and supports pre-retrieval ACL filtering—none of which fine-tuning handles reliably on its own.

**Q: Why must ingestion and query embeddings use the same model version?**
- Embedding models define distinct vector spaces. Comparing vectors produced by incompatible models yields meaningless similarity scores even if dimensions match. Track `embedding_model_version` in collection metadata when migrating models.

**Q: What is the difference between cosine similarity and Euclidean distance?**
- Cosine measures the angle between vectors (direction/semantic alignment), while Euclidean measures straight-line distance. When vectors are L2-normalized (`||v|| = 1`), both induce the exact same nearest-neighbor ranking.

**Q: Why combine dense search with BM25/sparse search (hybrid search)?**
- Dense embeddings capture paraphrases and concepts well, while lexical/sparse search excels at exact identifiers such as CVE numbers, error codes, SQL column names, and policy IDs. Reciprocal Rank Fusion (RRF) merges both rankings cleanly.

**Q: Why Qdrant over PostgreSQL + `pgvector`?**
- Qdrant offers native filterable HNSW (avoiding recall collapse under strict RBAC filters), built-in sparse+dense hybrid search, quantization, and straightforward container scaling. However, `pgvector` is often better when datasets are moderate and keeping ACID joins + RLS inside an existing PostgreSQL cluster simplifies operations.

---

## 3. AI Security Engineering (OWASP LLM Top 10)

**Q: Can a strong system prompt stop prompt injection?**
- No. System prompts are **reliability** guidance, not deterministic security boundaries. An attacker or malicious PDF can still try to override natural-language instructions. Enforce confidentiality, authorization, and safe tool access deterministically in backend code outside the model.

**Q: What is indirect prompt injection, and how does it affect RAG?**
- Hidden instructions inside retrieved documents (e.g., PDFs or emails) attempt to hijack the model's next action or exfiltrate context—for example, by rendering a markdown image URL carrying sensitive query parameters. Mitigations include explicit delimiters, treating retrieved text as untrusted data, disabling unsafe auto-loaded remote images/HTML in the UI, and requiring human confirmation for side-effecting tools.

**Q: Why is pre-retrieval ACL filtering strictly better than post-retrieval filtering?**
- Post-retrieval filtering wastes top-k slots on unauthorized documents (collapsing recall or returning zero results even when authorized docs exist) and increases the risk that a bug leaks restricted chunks into the prompt builder or telemetry logs. Pre-retrieval filtering with fail-closed behavior (`empty roles -> []`) keeps unauthorized data out of the pipeline entirely.

**Q: How do you handle insecure output handling?**
- Treat LLM output exactly like untrusted user input: escape/sanitize HTML before rendering (with strict CSP), validate structured JSON against strict Pydantic schemas, never pass raw model output into `eval`, shell commands, or concatenated SQL queries, and verify cited document IDs against the authorized retrieval set.

**Q: What is excessive agency and how do you prevent it?**
- Giving an LLM agent broad credentials or unchecked write/delete/email tools turns a prompt injection into a real security incident. Prevent it with least-privilege scoped tokens, allow-listed tool schemas, server-side argument checks, step/budget caps, audit logs, and human-in-the-loop approval for sensitive mutations.

---

## 4. Honest Project Walkthrough Tips (Assignment 3)

- Lead with the real problem, your exact personal contribution, and one genuine bug or design trade-off you solved.
- Be transparent about limitations (e.g., single-node DB, pending load testing) and explain concretely how you would harden it for production.
