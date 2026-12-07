# this is the "test/books_test.py" file...

# these tests use the "fake_api" fixture from conftest.py, so they use saved API responses
# instead of the real (live) open library API

import pytest

from app.books import parse_book, search_books, cover_url, book_details, BookSearchError, DEFAULT_PAGES
from conftest import load_mock_data

HAIL_MARY_DOCS = load_mock_data("search_hail_mary.json")["docs"]


def test_parse_book():
    book = parse_book(HAIL_MARY_DOCS[0])
    assert book["title"] == "Project Hail Mary"
    assert book["author"] == "Andy Weir"
    assert book["year"] == 2021
    assert book["pages"] == 496
    assert book["pages_estimated"] is False
    assert book["rating"] == round(HAIL_MARY_DOCS[0]["ratings_average"], 2)
    assert book["key"].startswith("/works/")
    assert len(book["subjects"]) > 0


def test_parse_book_missing_info():
    # the third result (a book summary) doesn't have a page count, cover, or rating
    book = parse_book(HAIL_MARY_DOCS[2])
    assert book["pages"] == DEFAULT_PAGES
    assert book["pages_estimated"] is True
    assert book["cover_id"] is None
    assert book["rating"] is None

    # a result with nothing but the required fields
    book = parse_book({"key": "/works/OL1W", "title": "Mystery Book"})
    assert book["author"] == "Unknown"
    assert book["num_ratings"] == 0
    assert book["subjects"] == []


def test_search_books(fake_api):
    books = search_books("project hail mary", limit=3)
    assert len(books) == 3
    assert books[0]["title"] == "Project Hail Mary"

    # checking what we asked the API for
    params = fake_api.calls[0]
    assert params["q"] == "project hail mary"
    assert params["limit"] == 3
    assert "sort" not in params
    assert "number_of_pages_median" in params["fields"]
    assert "User-Agent" in fake_api.headers[0]


def test_search_books_sorted(fake_api):
    search_books("fantasy", sort="rating")
    assert fake_api.calls[0]["sort"] == "rating"


def test_search_strips_spaces(fake_api):
    search_books("   the hobbit  ")
    assert fake_api.calls[0]["q"] == "the hobbit"


def test_empty_search(fake_api):
    for query in ["", "    "]:
        with pytest.raises(ValueError):
            search_books(query)
    assert len(fake_api.calls) == 0  # it shouldn't even call the API


def test_no_results(fake_api):
    fake_api.respond_with({"numFound": 0, "docs": []})
    assert search_books("xqzzvvbnm qwerty") == []


def test_retries_when_connection_drops(fake_api, connection_error):
    # fails twice, then works on the third try
    fake_api.respond_with(connection_error, connection_error, "search_hail_mary.json")
    books = search_books("project hail mary")
    assert len(fake_api.calls) == 3
    assert len(books) == 3


def test_gives_up_after_three_tries(fake_api, connection_error):
    fake_api.respond_with(connection_error)
    with pytest.raises(BookSearchError):
        search_books("project hail mary")
    assert len(fake_api.calls) == 3


def test_cover_url():
    assert cover_url(12345) == "https://covers.openlibrary.org/b/id/12345-M.jpg"
    assert cover_url(12345.0) == "https://covers.openlibrary.org/b/id/12345-M.jpg"
    assert cover_url(None) is None


def test_book_details():
    book = parse_book(HAIL_MARY_DOCS[0])
    details = book_details(book)
    assert details.startswith("Andy Weir · 2021 · 496 pages · ★ ")
    assert "ratings)" in details

    # the summary book has no page count or rating
    details = book_details(parse_book(HAIL_MARY_DOCS[2]))
    assert "page count unknown" in details
    assert "★" not in details
