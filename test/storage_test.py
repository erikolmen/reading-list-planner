# this is the "test/storage_test.py" file...

# these tests use the "data_folder" fixture from conftest.py, so they save to a temporary folder
# instead of the real "data" folder

from datetime import date, timedelta

import pytest

from app.books import parse_book
from app.storage import (save_reading_list, load_reading_list, save_settings, load_settings,
                         save_log, load_log, log_minutes, DEFAULT_SETTINGS)
from conftest import load_mock_data


def test_load_when_nothing_saved(data_folder):
    # first time opening the app: empty list, empty log, default settings
    assert load_reading_list() == []
    assert load_log() == {}

    settings = load_settings()
    assert settings["minutes_per_day"] == DEFAULT_SETTINGS["minutes_per_day"]
    assert settings["minutes_per_page"] == DEFAULT_SETTINGS["minutes_per_page"]
    assert settings["goal_books"] == DEFAULT_SETTINGS["goal_books"]
    assert settings["goal_date"] == date.today() + timedelta(days=45)
    assert settings["favorite_genres"] == []


def test_save_and_load_reading_list(data_folder):
    # real books from the saved API response, including one with no page count or cover
    books = []
    for doc in load_mock_data("search_hail_mary.json")["docs"]:
        books.append(parse_book(doc))

    save_reading_list(books)
    assert (data_folder / "reading_list.csv").exists()

    # everything should come back exactly the same (same types too, not just strings)
    assert load_reading_list() == books


def test_save_empty_reading_list(data_folder):
    save_reading_list([])
    assert load_reading_list() == []


def test_save_and_load_settings(data_folder):
    settings = {"minutes_per_day": 45, "minutes_per_page": 2.0, "goal_books": 6, "goal_date": date(2027, 3, 1),
                "favorite_genres": ["Fantasy", "Mystery & Thriller"]}
    save_settings(settings)
    assert load_settings() == settings


def test_load_settings_skips_unknown_genres(data_folder):
    # a genre that isn't in our GENRES list anymore just gets left out
    settings = {"minutes_per_day": 30, "minutes_per_page": 1.5, "goal_books": 4, "goal_date": date(2027, 3, 1),
                "favorite_genres": ["Fantasy", "Westerns"]}
    save_settings(settings)
    assert load_settings()["favorite_genres"] == ["Fantasy"]


def test_save_and_load_log(data_folder):
    log = {date(2026, 12, 5): 30, date(2026, 12, 6): 0, date(2026, 12, 7): 45}
    save_log(log)
    assert load_log() == log


def test_log_minutes():
    log = {}
    today = date.today()
    log_minutes(log, today, 30)
    assert log == {today: 30}

    # logging the same day again replaces the old value instead of adding to it
    log_minutes(log, today, 20)
    assert log == {today: 20}


def test_log_minutes_invalid():
    log = {}
    with pytest.raises(ValueError):
        log_minutes(log, date.today(), -5)
    with pytest.raises(ValueError):
        log_minutes(log, date.today(), 601)
    with pytest.raises(ValueError):
        log_minutes(log, date.today() + timedelta(days=1), 30)
    assert log == {}


def test_website_mode(data_folder, monkeypatch):
    # on the website, nothing gets saved to files (so visitors don't share one reading list)
    monkeypatch.setenv("WEBSITE_MODE", "true")
    book = parse_book(load_mock_data("search_hail_mary.json")["docs"][0])
    save_reading_list([book])
    save_log({date(2026, 12, 7): 30})
    save_settings({"minutes_per_day": 45, "minutes_per_page": 2.0, "goal_books": 6, "goal_date": date(2027, 3, 1),
                   "favorite_genres": ["Fantasy"]})
    assert list(data_folder.iterdir()) == []  # no files
    assert load_reading_list() == []
    assert load_log() == {}
    assert load_settings()["minutes_per_day"] == 30  # the default


def test_website_mode_ignores_saved_files(data_folder, monkeypatch):
    # even if there are files from before, the website doesn't show them to visitors
    save_log({date(2026, 12, 7): 30})
    monkeypatch.setenv("WEBSITE_MODE", "true")
    assert load_log() == {}
