# Final Submission Checklist

Use this checklist to verify everything before publishing and submitting your assignment.

---

## 1. Completed Components

- [x] Repository structure created matching all required directories and filenames.
- [x] `Assignment-1-Python-SQL/01_api_books.py` — modular paginated REST client, validation, SQLite schema, parameterized CRUD/UPSERT, structured JSON logging, ASCII table output.
- [x] `Assignment-1-Python-SQL/02_student_scores.py` — clearly labeled local mock dataset (`sample_scores.json`) + optional `--api-url` live API mode, validation, deduplication, pandas stats, CSV export, optional SQLite persistence, labeled matplotlib bar chart (`charts/student_scores.png`).
- [x] `Assignment-1-Python-SQL/03_csv_to_sqlite.py` — stdlib `csv` ingestion, normalization, strict email validation, deduplication (in-batch + across DB runs), batched transactional inserts, `invalid_users.csv` audit export, summary output.
- [x] `Assignment-1-Python-SQL/tests/` — offline-safe unit test suites covering API success/failure/pagination/timeout/invalid JSON, CRUD/UPSERT/SQLi safety, score stats/validation/chart/CSV/SQLite, and CSV validation/empty/headers/dedup/invalid export.
- [x] `Assignment-2-AI-LLM/` — Question 1 self-assessment framework (editable placeholders), Question 2 enterprise RAG architecture + Mermaid diagrams, Question 3 vector database deep dive + Qdrant selection + `pgvector` trade-offs + Python integration pattern, 4-way `comparison_table.md`, OWASP-aligned `ai_security_considerations.md`, and two generated PNG diagrams (`architecture_diagram.png`, `rag_workflow.png`).
- [x] `Assignment-3-Project/` — honest, editable project showcase templates with zero fabricated claims or links.
- [x] `docs/` — `assumptions.md`, `technical_decisions.md`, `execution_guide.md`, `interview_preparation.md`.
- [x] Root `README.md`, `requirements.txt`, `pyproject.toml`, `.gitignore`, and `LICENSE`.

---

## 2. Tested & Verified Components

- [x] `01_api_books.py` executed live against `https://openlibrary.org/search.json?q=python&limit=20` (fetched=20, valid=20, invalid=0, inserted=20, table rendered cleanly).
- [x] `02_student_scores.py` executed against `sample_scores.json` (`LOCAL_MOCK_DATA`: valid=10, avg=83.40, high=96.00, low=69.50, median=83.75, duplicates=1, invalid=4; chart PNG and CSV generated).
- [x] `03_csv_to_sqlite.py` executed against `sample_users.csv` (`batch-size=5`: total=16, inserted=8, duplicates=2, invalid=6; `invalid_users.csv` exported).
- [x] Automated tests: `python -m pytest` → **36 passed in 2.22s**.
- [x] Static linting: `python -m ruff check .` → **All checks passed**.
- [x] Visual inspection completed for `student_scores.png`, `architecture_diagram.png`, and `rag_workflow.png`.
- [x] Secret scan checked (no API keys, `.env`, private keys, or credentials stored in tracked source files).

---

## 3. Components Requiring Manual Verification

- [ ] Capture genuine terminal/output screenshots (if desired) and place them inside `screenshots/`.
- [ ] Review all Mermaid diagrams on GitHub after pushing to confirm GitHub's renderer displays them as expected.
- [ ] Optionally re-run `01_api_books.py` with `--max-pages 2` on your own network to observe multi-page pagination live.
- [ ] Re-test `pip install -r requirements.txt` inside a fresh virtual environment on the machine you use for submission.
- [ ] Verify that `03_csv_to_sqlite.py` second-run deduplication matches your expectations (note: `invalid_users.csv` and `*.db` runtime files are gitignored).

---

## 4. Candidate Information Still Requiring Input

Fill in every placeholder below before sharing the repository URL:

- [ ] `README.md` — `[CANDIDATE_FULL_NAME]`, `[CANDIDATE_EMAIL]`, GitHub profile URL, LinkedIn URL, graduation year, university name.
- [ ] `LICENSE` — `[CANDIDATE_FULL_NAME]`.
- [ ] `Assignment-2-AI-LLM/README.md` — Honest `[A / B / C]` ratings and verifiable evidence for LLMs, DL, AI, and ML.
- [ ] `Assignment-3-Project/project_overview.md` — Actual project name, URLs, description, stack, personal contribution, and 3 tailored challenge lines.
- [ ] `Assignment-3-Project/technical_architecture.md` — Real architecture diagram, backend/database/frontend details, and solved problems.
- [ ] `Assignment-3-Project/project_links.md` — Verified GitHub repository and live deployment URLs (or `N/A — Local Only`).

---

## 5. GitHub Publication Steps

> Note: This assignment is **not submitted** until you complete candidate placeholders, push to GitHub, open the repository URL in a browser to verify it, and submit that URL.

```powershell
# 1. Confirm Git is installed and available on PATH
git --version

# 2. Configure your real Git identity if not already set
git config --global user.name "Your Full Name"
git config --global user.email "your.email@example.com"

# 3. Initialize repository (skip if already initialized)
cd path\to\accuknox-ai-security-engineer-assignment
git init

# 4. Stage, review, and commit files
git add .
git status
git commit -m "feat: complete AccuKnox AI Security Engineer trainee assignment"

# 5. Create empty repo on GitHub named accuknox-ai-security-engineer-assignment, then link and push
git branch -M main
git remote add origin https://github.com/theyogendra/AccuKnox-.git
git push -u origin main
```

After pushing:
1. Open the GitHub URL in an incognito window (if public) to verify readability, rendered diagrams, and zero exposed secrets.
2. Confirm no `.db`, `.env`, `.venv`, `__pycache__`, or cache files were committed.
