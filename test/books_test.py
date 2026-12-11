# this is the "test/books_test.py" file...

# these tests use the "fake_api" fixture from conftest.py, so they use saved API responses
# instead of the real (live) open library API

import pytest

from app.books import (parse_book, search_books, cover_url, book_details, book_genres, taste_profile, recommend,
                       favorite_genres_first, max_pages, books_i_can_finish, BookSearchError, DEFAULT_PAGES)
from conftest import load_mock_data

HAIL_MARY_DOCS = load_mock_data("search_hail_mary.json")["docs"]


def make_reading_list():
    # the books from our notebook: The Hobbit, Educated, Atomic Habits, and Project Hail Mary
    reading_list = []
    for doc in load_mock_data("list_books.json")["docs"] + HAIL_MARY_DOCS[0:1]:
        reading_list.append(parse_book(doc))
    return reading_list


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


def test_book_genres():
    subjects = parse_book(HAIL_MARY_DOCS[0])["subjects"]
    # with only 1 matching subject, a single "Thrillers / Suspense" tag makes it a thriller
    assert book_genres(subjects, min_matches=1) == ["Science Fiction", "Mystery & Thriller"]
    # requiring 2 matching subjects fixes that
    assert book_genres(subjects) == ["Science Fiction"]
    assert book_genres([]) == []


def test_taste_profile():
    reading_list = make_reading_list()
    profile = taste_profile(reading_list)
    assert len(profile) == 5
    assert ("Fantasy", 1) in profile
    assert ("Self-Help", 1) in profile

    # adding another sci-fi book makes Science Fiction the top genre
    reading_list.append({"key": "/works/OL2W", "title": "Another Sci-Fi Book",
                         "subjects": ["Science fiction", "Fiction, science fiction, general"]})
    assert taste_profile(reading_list)[0] == ("Science Fiction", 2)


def test_recommend(fake_api):
    fake_api.respond_with("search_scifi_short.json")  # every genre search gets the same saved results
    reading_list = make_reading_list()
    reading_list.append({"key": "/works/OL-animal-farm", "title": "Animal Farm", "subjects": []})

    recs = recommend(reading_list)

    assert len(fake_api.calls) == 5  # one search for each of the 5 genres
    assert fake_api.calls[0]["sort"] == "rating"
    assert "ratings_count:[100 TO *]" in fake_api.calls[0]["q"]
    assert 'subject:"science fiction"' in [call["q"].split(" ratings")[0] for call in fake_api.calls]

    # 2 per genre, no repeats, and nothing that's already on the list (like Animal Farm)
    titles = [book["title"] for book in recs]
    # (the saved results only have 9 books that aren't on the list, so the last genre only gets 1)
    assert len(recs) == 9
    assert len(titles) == len(set(titles))
    assert "Animal Farm" not in titles
    for book in recs:
        assert book["because_you_like"] in ["Fantasy", "Memoir & Biography", "Self-Help", "Business", "Science Fiction"]


def test_recommend_empty_list(fake_api):
    assert recommend([]) == []
    assert len(fake_api.calls) == 0


def test_favorite_genres_first():
    reading_list = make_reading_list()  # Fantasy, Memoir & Biography, Self-Help, Business, Science Fiction
    genres = favorite_genres_first(reading_list, ["Romance", "Fantasy"])
    # the picked genres go first, then the list's genres (without repeating Fantasy)
    assert genres[0:2] == ["Romance", "Fantasy"]
    assert len(genres) == 6
    assert genres.count("Fantasy") == 1

    assert favorite_genres_first([], ["History"]) == ["History"]
    assert favorite_genres_first([]) == []


def test_recommend_with_favorite_genres(fake_api):
    fake_api.respond_with("search_scifi_short.json")
    # an empty reading list still gets recommendations if the user picked genres
    recs = recommend([], favorite_genres=["Romance"])
    assert len(fake_api.calls) == 1
    assert 'subject:"romance"' in fake_api.calls[0]["q"]
    assert len(recs) == 2
    assert recs[0]["because_you_like"] == "Romance"


def test_max_pages():
    assert max_pages(7, 60, 1.5) == 280
    assert max_pages(2, 90, 1.5) == 120
    with pytest.raises(ValueError):
        max_pages(0, 60, 1.5)


def test_books_i_can_finish(fake_api):
    fake_api.respond_with("search_scifi_short.json")
    books = books_i_can_finish(7, 60, 1.5, genre="Science Fiction")

    query = fake_api.calls[0]["q"]
    assert 'subject:"science fiction"' in query
    assert "number_of_pages_median:[50 TO 280]" in query
    assert len(books) == 5
    for book in books:
        assert book["pages"] <= 280


def test_books_i_can_finish_skips_list_books(fake_api):
    fake_api.respond_with("search_scifi_short.json")
    reading_list = [{"key": "/works/x", "title": "The Hitchhiker's Guide to the Galaxy"}]
    books = books_i_can_finish(2, 90, 1.5, reading_list=reading_list)
    assert "subject:" not in fake_api.calls[0]["q"]
    assert "The Hitchhiker's Guide to the Galaxy" not in [book["title"] for book in books]


def test_books_i_can_finish_not_enough_time(fake_api):
    # 1 day x 10 minutes = 6 pages, which is too short for any real book
    assert books_i_can_finish(1, 10, 1.5) == []
    assert len(fake_api.calls) == 0
