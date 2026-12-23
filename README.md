# AccuKnox AI Security Engineer Trainee Assignment

A complete, modular, tested repository covering **Python & SQL Database Engineering (Assignment 1)**, **AI / LLM / RAG / Vector Databases & AI Security Engineering (Assignment 2)**, and an **honest, editable Project Showcase template (Assignment 3)**.

---

## Candidate Information (Edit Before Submission)

| Field | Value |
| :--- | :--- |
| **Full Name** | `[PUVVADA YOGENDRA GUPTHA]` |
| **Email** | `[Puvvadayogendraguptha@gmail.com]` |
| **GitHub Profile** | `[https://github.com/theyogendra]` |
| **LinkedIn Profile** | `[https://www.linkedin.com/in/puvvada-yogendra/]` |
| **Degree** | B.Tech in Computer Science (`[2025]`, `[Kalasalingam university]`) |
| **Target Role** | AI Security Engineer Trainee — AccuKnox |

---

## Assignment Overview

| Part | Focus Area | Status |
| :--- | :--- | :--- |
| **Assignment 1** | REST API ingestion + SQLite CRUD (`01_api_books.py`), student-score analytics + bar chart (`02_student_scores.py`), batched CSV-to-SQLite import (`03_csv_to_sqlite.py`), offline-safe `pytest` suites | Implemented, executed, and tested |
| **Assignment 2** | Self-assessment framework (editable placeholders), enterprise permission-aware RAG chatbot architecture, vector database deep dive + Qdrant selection + 4-way comparison, OWASP-aligned AI security design, visual PNG + Mermaid diagrams | Complete (candidate self-ratings left as placeholders) |
| **Assignment 3** | Structured showcase templates for the candidate's strongest real software project (zero fabricated details or URLs) | Editable templates ready for candidate input |

---

## Repository Structure

```text
accuknox-ai-security-engineer-assignment/
│
├── README.md
├── FINAL_SUBMISSION_CHECKLIST.md
├── requirements.txt
├── pyproject.toml
├── .gitignore
├── LICENSE
│
├── Assignment-1-Python-SQL/
│   ├── README.md
│   ├── 01_api_books.py
│   ├── 02_student_scores.py
│   ├── 03_csv_to_sqlite.py
│   ├── sample_users.csv
│   ├── sample_scores.json
│   ├── database/
│   │   └── .gitkeep
│   ├── charts/
│   │   └── student_scores.png
│   └── tests/
│       ├── test_api_books.py
│       ├── test_student_scores.py
│       └── test_csv_import.py
│
├── Assignment-2-AI-LLM/
│   ├── README.md
│   ├── llm_architecture.md
│   ├── vector_database.md
│   ├── ai_security_considerations.md
│   ├── comparison_table.md
│   ├── architecture_diagram.png
│   └── rag_workflow.png
│
├── Assignment-3-Project/
│   ├── README.md
│   ├── project_overview.md
│   ├── technical_architecture.md
│   └── project_links.md
│
├── screenshots/
│   └── .gitkeep
│
└── docs/
    ├── assumptions.md
    ├── technical_decisions.md
    ├── execution_guide.md
    └── interview_preparation.md
```

---

## Technologies Used

- **Language:** Python 3.11+ (validated on Python 3.14.3)
- **HTTP & Data:** `requests`, `pandas`, `csv`, `json`
- **Database:** `sqlite3` (parameterized queries, transactions, `UNIQUE`/`CHECK` constraints, `UPSERT`, `INSERT OR IGNORE`)
- **Visualization:** `matplotlib` (non-interactive `Agg` backend)
- **Testing & Linting:** `pytest`, `ruff`
- **Architecture Design (Assignment 2):** FastAPI, OIDC/JWT, Qdrant (with PostgreSQL/`pgvector` comparison), self-hosted or enterprise-managed LLMs, OWASP Top 10 for LLM Applications (2025)

---

## Installation & Environment Setup

### Windows PowerShell
```powershell
git clone https://github.com/theyogendra/AccuKnox-.git
cd AccuKnox-
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Linux / macOS
```bash
git clone https://github.com/theyogendra/AccuKnox-.git
cd AccuKnox-
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

No `.env` file or API keys are required to run Assignment 1 or its automated test suite.

---

## Execution Instructions

### Assignment 1 – Python & SQL

```powershell
# Problem 1: Fetch books from Open Library API and store in SQLite (requires internet)
python Assignment-1-Python-SQL/01_api_books.py --query python --limit 20 --max-pages 1

# Problem 2: Analyze local mock student scores, export CSV, generate bar chart
python Assignment-1-Python-SQL/02_student_scores.py

# Problem 2 (optional): Live REST API + SQLite persistence
python Assignment-1-Python-SQL/02_student_scores.py --api-url https://your-api.example/scores --db-path Assignment-1-Python-SQL/database/student_scores.db

# Problem 3: Validate and batch-import users from CSV into SQLite
python Assignment-1-Python-SQL/03_csv_to_sqlite.py --csv-path Assignment-1-Python-SQL/sample_users.csv --batch-size 100
```

On Linux/macOS, substitute `python3` if `python` is not mapped to Python 3.

See [docs/execution_guide.md](docs/execution_guide.md) for complete CLI options and output paths.

---

## Testing & Code Quality

All automated tests run **offline** using mocked `requests.Session` objects and isolated `tmp_path` directories:

```powershell
# Run full automated test suite
pytest

# Run static linting and formatting checks
ruff check .
```

If `pytest` or `ruff` are not on your shell `PATH`, run `python -m pytest` and `python -m ruff check .`.

---

## Architecture Overview (Assignment 2)

```mermaid
flowchart LR
    UI["Web Chat UI"] --> GW["API Gateway<br/>(TLS + Rate Limit)"]
    GW --> API["FastAPI Backend<br/>(OIDC + Server-Side RBAC)"]
    API --> EMB["Embedding Model"]
    EMB --> VDB[("Qdrant Vector DB<br/>(Filterable HNSW + ACLs)")]
    VDB --> CTX["Reranker &<br/>Delimited Context Builder"]
    CTX --> LLM["LLM Inference<br/>(Grounded + Token Caps)"]
    LLM --> VAL["Output Validator<br/>(Citations, PII/Secret Scan, XSS Escape)"]
    VAL --> UI
```

Full diagrams:
- [Assignment-2-AI-LLM/architecture_diagram.png](Assignment-2-AI-LLM/architecture_diagram.png)
- [Assignment-2-AI-LLM/rag_workflow.png](Assignment-2-AI-LLM/rag_workflow.png)
- Detailed Mermaid architecture, sequence, vector-retrieval, and security diagrams inside `Assignment-2-AI-LLM/`.

---

## Assignment-Wise Explanation

### Assignment 1 – Python & Database Engineering
- **[01_api_books.py](Assignment-1-Python-SQL/01_api_books.py):** Paginated Open Library client with timeouts, HTTP/network/JSON validation, `BookRecord` validation, SQLite `books` schema (`external_id UNIQUE`, `CHECK` constraints), parameterized CRUD (`save_books` UPSERT, `get_books`, `update_book`, `delete_book`), structured JSON logging, and ASCII table output.
- **[02_student_scores.py](Assignment-1-Python-SQL/02_student_scores.py):** Loads clearly disclosed `LOCAL_MOCK_DATA` from `sample_scores.json` (or `--api-url` for live JSON), validates `[0, 100]` numeric scores, rejects missing/boolean/non-finite entries, deduplicates records, computes average/highest/lowest/median with `pandas`, exports CSV, optionally saves to SQLite, and generates a labeled bar chart with mean/median reference lines.
- **[03_csv_to_sqlite.py](Assignment-1-Python-SQL/03_csv_to_sqlite.py):** Reads UTF-8/BOM CSV via stdlib `csv`, normalizes whitespace/case, enforces strict email syntax validation, deduplicates within the batch and across database runs via `INSERT OR IGNORE`, performs batched transactional inserts (`BEGIN` / `executemany` / `COMMIT` with `ROLLBACK` on error), exports invalid rows to `invalid_users.csv`, and prints a full audit summary.

### Assignment 2 – AI, LLM, Vector Databases & Security
- **[README.md](Assignment-2-AI-LLM/README.md):** Honest A/B/C self-assessment framework with editable candidate placeholders.
- **[llm_architecture.md](Assignment-2-AI-LLM/llm_architecture.md):** 15-layer enterprise knowledge-base chatbot architecture, Mermaid flowchart + sequence diagram, RAG vs. fine-tuning analysis, and trade-offs (hallucinations, context window, latency, cost, privacy, prompt injection, unauthorized access).
- **[vector_database.md](Assignment-2-AI-LLM/vector_database.md):** Embeddings, cosine vs. Euclidean distance, ANN/HNSW, metadata filtering, hybrid search, Qdrant justification (plus when PostgreSQL/`pgvector` wins), payload schema, and fail-closed Python query pattern.
- **[comparison_table.md](Assignment-2-AI-LLM/comparison_table.md):** Side-by-side matrix for PostgreSQL+`pgvector`, Qdrant, Chroma, and Milvus.
- **[ai_security_considerations.md](Assignment-2-AI-LLM/ai_security_considerations.md):** OWASP LLM Top 10 (2025) threat mapping, security controls vs. reliability distinction, practical mitigations, and defense-in-depth diagram.

### Assignment 3 – Project Showcase
- Editable templates in [Assignment-3-Project/](Assignment-3-Project/) covering project overview, personal contribution, *"Why This Project Was Technically Challenging"*, technical architecture, and verified link checklist.

---

## Security Considerations Summary

- **Assignment 1 code:** Parameterized SQL placeholders everywhere (no SQL interpolation), explicit request timeouts, strict input/schema validation, BOM-safe UTF-8 parsing, no hardcoded secrets, and `.gitignore` exclusions for `.env`, keys, and runtime SQLite databases.
- **Assignment 2 design:** Treats prompts as reliability aids—not security boundaries—and enforces OIDC/JWT auth, mandatory pre-retrieval ACL filtering (fail-closed), untrusted-context delimiting, output validation/escaping, least-privilege tool scoping with HITL approvals, secret vaulting, rate limiting, and audit logging.

---

## Results & Screenshots

- **Problem 1 live API verification:** Executed against `https://openlibrary.org/search.json?q=python&limit=20` → fetched 20 books, validated 20/20, inserted 20/20 into SQLite, and printed the formatted table.
- **Problem 2 generated chart:** [Assignment-1-Python-SQL/charts/student_scores.png](Assignment-1-Python-SQL/charts/student_scores.png) (generated from clearly labeled synthetic mock data in `sample_scores.json`).
- **Terminal screenshots:** No fabricated screenshots are included. Before final submission, capture genuine screenshots of program runs and `pytest`/`ruff` output and place them in `screenshots/`.

---

## Limitations & Assumptions

- `02_student_scores.py` defaults to synthetic local mock data (`LOCAL_MOCK_DATA`) because no stable unauthenticated public student-grade API exists.
- Email validation in `03_csv_to_sqlite.py` checks format syntax only, not SMTP/MX deliverability.
- Assignment 2's Qdrant Python snippet is an architectural illustration (not a live deployed cluster).
- Assignment 3 and candidate self-assessment ratings contain editable placeholders requiring candidate input before submission.
- Full details: [docs/assumptions.md](docs/assumptions.md) and [docs/technical_decisions.md](docs/technical_decisions.md).

---

## License

Released under the [MIT License](LICENSE). Replace `[CANDIDATE_FULL_NAME]` in `LICENSE` before publishing.
