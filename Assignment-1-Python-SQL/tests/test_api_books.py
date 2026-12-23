"""Automated unit tests for 01_api_books.py using mocked HTTP responses."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import pytest
import requests


def _load_module() -> ModuleType:
    module_path = Path(__file__).resolve().parent.parent / "01_api_books.py"
    spec = importlib.util.spec_from_file_location("api_books_module", module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    import sys

    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


api_books = _load_module()


def _mock_response(status_code: int = 200, json_data: object | None = None, json_error: bool = False) -> MagicMock:
    response = MagicMock(spec=requests.Response)
    response.status_code = status_code
    if status_code >= 400:
        http_err = requests.exceptions.HTTPError(f"{status_code} Error", response=response)
        response.raise_for_status.side_effect = http_err
    else:
        response.raise_for_status.return_value = None

    if json_error:
        response.json.side_effect = ValueError("Invalid JSON")
    else:
        response.json.return_value = json_data
    return response


class TestFetchBooks:
    def test_fetch_single_page_success(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            200,
            {
                "numFound": 2,
                "docs": [
                    {"key": "/works/OL1W", "title": "Fluent Python", "author_name": ["Luciano Ramalho"], "first_publish_year": 2015},
                    {"key": "/works/OL2W", "title": "Python Cookbook", "author_name": ["David Beazley"], "first_publish_year": 2013},
                ],
            },
        )

        docs = api_books.fetch_books(query="python", limit=20, max_pages=1, session=session)
        assert len(docs) == 2
        assert docs[0]["title"] == "Fluent Python"
        session.get.assert_called_once()
        _, kwargs = session.get.call_args
        assert kwargs["timeout"] == api_books.DEFAULT_TIMEOUT_SECONDS
        assert kwargs["params"] == {"q": "python", "limit": 20, "offset": 0}

    def test_fetch_pagination_multiple_pages(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.side_effect = [
            _mock_response(
                200,
                {
                    "numFound": 4,
                    "docs": [
                        {"key": "/works/OL1W", "title": "Book 1"},
                        {"key": "/works/OL2W", "title": "Book 2"},
                    ],
                },
            ),
            _mock_response(
                200,
                {
                    "numFound": 4,
                    "docs": [
                        {"key": "/works/OL3W", "title": "Book 3"},
                    ],
                },
            ),
        ]

        docs = api_books.fetch_books(query="python", limit=2, max_pages=3, session=session)
        assert [d["key"] for d in docs] == ["/works/OL1W", "/works/OL2W", "/works/OL3W"]
        assert session.get.call_count == 2
        assert session.get.call_args_list[1].kwargs["params"]["offset"] == 2

    def test_fetch_timeout_raises_api_error(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.side_effect = requests.exceptions.Timeout("Timed out")

        with pytest.raises(api_books.APIFetchError, match="timed out"):
            api_books.fetch_books(session=session)

    def test_fetch_http_error_raises_api_error(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(503)

        with pytest.raises(api_books.APIFetchError, match="503"):
            api_books.fetch_books(session=session)

    def test_fetch_invalid_json_raises_api_error(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, json_error=True)

        with pytest.raises(api_books.APIFetchError, match="Invalid JSON"):
            api_books.fetch_books(session=session)

    def test_fetch_missing_docs_list_raises_api_error(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, {"numFound": 0})

        with pytest.raises(api_books.APIFetchError, match="docs"):
            api_books.fetch_books(session=session)


class TestValidateBook:
    def test_valid_book_with_multiple_authors(self) -> None:
        record = api_books.validate_book(
            {
                "key": " /works/OL123W ",
                "title": "  Clean   Python  ",
                "author_name": ["Author One", "Author Two"],
                "first_publish_year": 2021,
            }
        )
        assert record is not None
        assert record.external_id == "/works/OL123W"
        assert record.title == "Clean Python"
        assert record.author == "Author One, Author Two"
        assert record.publication_year == 2021

    def test_missing_author_and_invalid_year_normalized(self) -> None:
        record = api_books.validate_book(
            {
                "key": "/works/OL999W",
                "title": "Unknown Author Book",
                "author_name": [],
                "first_publish_year": "not-a-year",
            }
        )
        assert record is not None
        assert record.author == "Unknown Author"
        assert record.publication_year is None

    def test_missing_required_fields_rejected(self) -> None:
        assert api_books.validate_book({"title": "No Key"}) is None
        assert api_books.validate_book({"key": "/works/OL1W"}) is None
        assert api_books.validate_book({"key": "", "title": "Blank Key"}) is None
        assert api_books.validate_book({"key": "/works/OL1W", "title": "   "}) is None

    def test_boolean_and_out_of_range_year_normalized_to_none(self) -> None:
        bool_year = api_books.validate_book({"key": "/works/1", "title": "Bool Year", "first_publish_year": True})
        future_year = api_books.validate_book({"key": "/works/2", "title": "Future Year", "first_publish_year": 9999})
        assert bool_year is not None and bool_year.publication_year is None
        assert future_year is not None and future_year.publication_year is None


class TestDatabaseCRUD:
    def test_insert_upsert_and_skip_invalid(self, tmp_path: Path) -> None:
        db_path = api_books.initialize_database(tmp_path / "books.db")
        initial = api_books.save_books(
            db_path,
            [
                {"key": "/works/OL1W", "title": "Original Title", "author_name": ["Alice"], "first_publish_year": 2020},
                {"title": "Invalid Missing Key"},
            ],
        )
        assert initial.inserted == 1
        assert initial.updated == 0
        assert initial.skipped == 1

        upserted = api_books.save_books(
            db_path,
            [
                {"key": "/works/OL1W", "title": "Updated Title", "author_name": ["Alice B."], "first_publish_year": 2022},
                {"key": "/works/OL2W", "title": "Second Book", "author_name": ["Bob"], "first_publish_year": 2019},
            ],
        )
        assert upserted.inserted == 1
        assert upserted.updated == 1

        stored = api_books.get_books(db_path)
        assert len(stored) == 2
        assert stored[0]["title"] == "Updated Title"
        assert stored[0]["author"] == "Alice B."
        assert stored[0]["publication_year"] == 2022

    def test_update_delete_and_parameterized_search(self, tmp_path: Path) -> None:
        db_path = api_books.initialize_database(tmp_path / "books.db")
        api_books.save_books(
            db_path,
            [
                {"key": "/works/OL1W", "title": "Security Engineering", "author_name": ["Ross Anderson"], "first_publish_year": 2020},
                {"key": "/works/OL2W", "title": "Python Testing", "author_name": ["Brian Okken"], "first_publish_year": 2022},
            ],
        )

        # Injection string must be treated strictly as literal search text.
        injected = api_books.get_books(db_path, search_title="' OR '1'='1")
        assert injected == []

        filtered = api_books.get_books(db_path, search_title="python")
        assert len(filtered) == 1
        assert filtered[0]["external_id"] == "/works/OL2W"

        assert api_books.update_book(db_path, "/works/OL2W", title="Python Testing 2nd Ed", publication_year=2023) is True
        assert api_books.update_book(db_path, "/works/MISSING", title="Nope") is False

        assert api_books.delete_book(db_path, "/works/OL1W") is True
        assert api_books.delete_book(db_path, "/works/OL1W") is False

        remaining = api_books.get_books(db_path)
        assert len(remaining) == 1
        assert remaining[0]["title"] == "Python Testing 2nd Ed"

    def test_format_books_table(self, tmp_path: Path) -> None:
        assert "No books found" in api_books.format_books_table([])
        table = api_books.format_books_table(
            [{"id": 1, "external_id": "/works/OL1W", "title": "Fluent Python", "author": "Luciano Ramalho", "publication_year": 2015}]
        )
        assert "Fluent Python" in table
        assert "Luciano Ramalho" in table
        assert "2015" in table
