# Execution Guide

Step-by-step instructions to set up, run, lint, and test this repository on **Windows PowerShell** and **Linux/macOS (bash/zsh)**.

---

## 1. Prerequisites

- Python 3.11 or newer (`python --version`)
- `pip`
- Git (for version control and GitHub submission)

---

## 2. Clone & Virtual Environment Setup

### Windows PowerShell
```powershell
cd path\to\accuknox-ai-security-engineer-assignment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Linux / macOS
```bash
cd path/to/accuknox-ai-security-engineer-assignment
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## 3. Running Assignment 1 Programs

### Problem 1: Open Library Books API → SQLite
Fetches live book data from `https://openlibrary.org/search.json` (requires internet access):

```powershell
python Assignment-1-Python-SQL/01_api_books.py --query python --limit 20 --max-pages 1
```

Optional multi-page pagination:
```powershell
python Assignment-1-Python-SQL/01_api_books.py --query security --limit 10 --max-pages 2 --timeout 15
```

Generated database: `Assignment-1-Python-SQL/database/books.db` (gitignored).

### Problem 2: Student Scores Analysis & Bar Chart
Runs offline using clearly labeled synthetic mock data (`Assignment-1-Python-SQL/sample_scores.json`):

```powershell
python Assignment-1-Python-SQL/02_student_scores.py
```

Optional live API endpoint + SQLite persistence:
```powershell
python Assignment-1-Python-SQL/02_student_scores.py `
  --api-url https://your-api.example/scores `
  --db-path Assignment-1-Python-SQL/database/student_scores.db
```

Generated outputs:
- Chart: `Assignment-1-Python-SQL/charts/student_scores.png`
- CSV: `Assignment-1-Python-SQL/charts/processed_student_scores.csv`

### Problem 3: CSV User Import → SQLite
```powershell
python Assignment-1-Python-SQL/03_csv_to_sqlite.py `
  --csv-path Assignment-1-Python-SQL/sample_users.csv `
  --batch-size 100
```

Generated outputs:
- Database: `Assignment-1-Python-SQL/database/users.db` (gitignored)
- Rejected rows: `Assignment-1-Python-SQL/invalid_users.csv` (gitignored)

---

## 4. Running Automated Tests & Linting

Both commands run offline with zero external API calls:

```powershell
# Run pytest suite
pytest

# Run Ruff linter
ruff check .
```

If `ruff` or `pytest` is not on your shell `PATH` (for example, on Windows user installs without Scripts on `PATH`), invoke them via Python:

```powershell
python -m pytest
python -m ruff check .
```

---

## 5. GitHub Publication Commands

> Only push after reviewing all files, filling candidate placeholders, and verifying no secrets are tracked.

```powershell
git init
git add .
git commit -m "feat: complete AccuKnox AI Security Engineer trainee assignment"
git branch -M main
git remote add origin https://github.com/theyogendra/AccuKnox-.git
git push -u origin main
```
