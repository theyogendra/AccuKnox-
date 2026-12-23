"""Automated unit tests for 03_csv_to_sqlite.py."""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_module() -> ModuleType:
    module_path = Path(__file__).resolve().parent.parent / "03_csv_to_sqlite.py"
    spec = importlib.util.spec_from_file_location("csv_to_sqlite_module", module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


csv_importer = _load_module()


class TestEmailValidation:
    @pytest.mark.parametrize(
        "email",
        [
            "alice@example.com",
            "first.last+tag@sub.domain.co.in",
            "user_123@company-name.org",
        ],
    )
    def test_valid_emails(self, email: str) -> None:
        is_valid, err = csv_importer.validate_email(email)
        assert is_valid is True
        assert err is None

    @pytest.mark.parametrize(
        "email",
        [
            "",
            "plain-string",
            "two@@example.com",
            "user name@example.com",
            ".leadingdot@example.com",
            "trailingdot.@example.com",
            "double..dot@example.com",
            "user@domain..com",
            "user@localhost",
            "user@example.c",
        ],
    )
    def test_invalid_emails(self, email: str) -> None:
        is_valid, err = csv_importer.validate_email(email)
        assert is_valid is False
        assert err is not None


class TestCsvImport:
    def test_import_normalizes_deduplicates_and_exports_invalid(self, tmp_path: Path) -> None:
        csv_path = tmp_path / "users.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "name,email",
                    "Alice Smith,  ALICE@EXAMPLE.COM  ",
                    "Bob Jones,bob@example.org",
                    "Alice Duplicate,alice@example.com",
                    ",missing.name@example.com",
                    "Missing Email,",
                    "Bad Email,not-an-email",
                    "Charlie   Brown,charlie@example.net",
                    "Injection'); DROP TABLE users;--,safe@example.com",
                ]
            ),
            encoding="utf-8",
        )
        db_path = tmp_path / "users.db"
        invalid_path = tmp_path / "invalid.csv"

        summary = csv_importer.import_users_from_csv(
            csv_path=csv_path,
            db_path=db_path,
            invalid_csv_path=invalid_path,
            batch_size=2,
        )

        assert summary.total_rows == 8
        assert summary.inserted == 4
        assert summary.skipped_duplicates == 1
        assert summary.invalid_records == 3

        users = csv_importer.get_users(db_path)
        assert len(users) == 4
        emails = {u["email"] for u in users}
        assert emails == {
            "alice@example.com",
            "bob@example.org",
            "charlie@example.net",
            "safe@example.com",
        }
        assert any(u["name"] == "Charlie Brown" for u in users)

        with invalid_path.open("r", encoding="utf-8", newline="") as handle:
            invalid_rows = list(csv.DictReader(handle))
        assert len(invalid_rows) == 3
        reasons = {r["reason"] for r in invalid_rows}
        assert "missing_name" in reasons
        assert "missing_email" in reasons
        assert "invalid_at_symbol_count" in reasons

        # Re-importing the same CSV must skip all valid rows as duplicates.
        rerun = csv_importer.import_users_from_csv(
            csv_path=csv_path,
            db_path=db_path,
            invalid_csv_path=invalid_path,
        )
        assert rerun.inserted == 0
        assert rerun.skipped_duplicates == 5
        assert rerun.invalid_records == 3

    def test_empty_csv_handled_gracefully(self, tmp_path: Path) -> None:
        empty_csv = tmp_path / "empty.csv"
        empty_csv.write_text("", encoding="utf-8")
        db_path = tmp_path / "empty.db"
        invalid_path = tmp_path / "invalid_empty.csv"

        summary = csv_importer.import_users_from_csv(
            csv_path=empty_csv,
            db_path=db_path,
            invalid_csv_path=invalid_path,
        )
        assert summary.total_rows == 0
        assert summary.inserted == 0
        assert summary.skipped_duplicates == 0
        assert summary.invalid_records == 0
        assert invalid_path.exists()

    def test_missing_required_headers_raises(self, tmp_path: Path) -> None:
        bad_csv = tmp_path / "bad_headers.csv"
        bad_csv.write_text("full_name,mail\nAlice,alice@example.com\n", encoding="utf-8")

        with pytest.raises(ValueError, match="name"):
            csv_importer.import_users_from_csv(
                csv_path=bad_csv,
                db_path=tmp_path / "bad.db",
                invalid_csv_path=tmp_path / "bad_invalid.csv",
            )
