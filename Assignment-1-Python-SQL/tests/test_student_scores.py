"""Automated unit tests for 02_student_scores.py."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import pandas as pd
import pytest
import requests


def _load_module() -> ModuleType:
    module_path = Path(__file__).resolve().parent.parent / "02_student_scores.py"
    spec = importlib.util.spec_from_file_location("student_scores_module", module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


student_scores = _load_module()


class TestFetching:
    def test_fetch_scores_from_api_success(self) -> None:
        session = MagicMock(spec=requests.Session)
        response = MagicMock(spec=requests.Response)
        response.raise_for_status.return_value = None
        response.json.return_value = {"students": [{"student_id": "S1", "name": "Alice", "score": 90}]}
        session.get.return_value = response

        rows = student_scores.fetch_scores_from_api("https://example.test/scores", session=session)
        assert len(rows) == 1
        assert rows[0]["name"] == "Alice"

    def test_fetch_scores_from_api_network_failure(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.side_effect = requests.exceptions.ConnectionError("Offline")

        with pytest.raises(student_scores.ScoreDataError, match="Failed to fetch"):
            student_scores.fetch_scores_from_api("https://example.test/scores", session=session)

    def test_load_mock_scores_reads_sample_file(self) -> None:
        rows = student_scores.load_mock_scores()
        assert len(rows) >= 10
        assert any(r.get("student_id") == "STU-001" for r in rows)


class TestProcessingAndStats:
    def test_statistics_validation_and_deduplication(self) -> None:
        raw = [
            {"student_id": "S1", "name": "Alice", "score": 80},
            {"student_id": "S2", "name": "Bob", "score": 90},
            {"student_id": "S3", "name": "Charlie", "score": 70},
            {"student_id": "S4", "name": "Diana", "score": 100},
            {"student_id": "S1", "name": "Alice Duplicate", "score": 60},  # duplicate ID
            {"student_id": "S5", "name": "Eve", "score": None},  # missing score
            {"student_id": "S6", "name": "Frank", "score": 105},  # out of range
            {"student_id": "S7", "name": "Grace", "score": -2},  # negative
            {"student_id": "S8", "name": "Heidi", "score": True},  # bool rejected
            {"student_id": "S9", "name": "Ivan", "score": float("nan")},  # NaN
            {"student_id": "S10", "name": "   ", "score": 88},  # missing name
        ]

        report = student_scores.process_scores(raw, source_label="UNIT_TEST")
        stats = report.statistics

        assert stats.count == 4
        assert stats.average == 85.0
        assert stats.highest == 100.0
        assert stats.lowest == 70.0
        assert stats.median == 85.0
        assert stats.duplicates_removed == 1
        assert stats.invalid_records == 6

    def test_empty_dataset_raises(self) -> None:
        with pytest.raises(student_scores.ScoreDataError, match="empty"):
            student_scores.process_scores([])

    def test_all_invalid_records_raises(self) -> None:
        with pytest.raises(student_scores.ScoreDataError, match="No valid"):
            student_scores.process_scores([{"name": "Bad", "score": 150}])


class TestExportsAndChart:
    def test_generate_chart_csv_and_sqlite(self, tmp_path: Path) -> None:
        raw = [
            {"student_id": "S1", "name": "Alice", "score": 88.5},
            {"student_id": "S2", "name": "Bob", "score": 73.5},
            {"student_id": "S3", "name": "Charlie", "score": 94.0},
        ]
        report = student_scores.process_scores(raw, source_label="UNIT_TEST")

        chart_path = student_scores.generate_bar_chart(report, tmp_path / "scores.png")
        assert chart_path.exists()
        assert chart_path.stat().st_size > 1024

        csv_path = student_scores.export_scores_csv(report, tmp_path / "scores.csv")
        assert csv_path.exists()
        exported = pd.read_csv(csv_path)
        assert list(exported.columns) == ["student_id", "name", "score", "diff_from_average"]
        assert len(exported) == 3

        db_path = tmp_path / "scores.db"
        count = student_scores.save_scores_to_sqlite(report, db_path)
        assert count == 3
        with sqlite3.connect(str(db_path)) as conn:
            total = conn.execute("SELECT COUNT(*) FROM student_scores;").fetchone()[0]
        assert total == 3
