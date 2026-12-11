# this is the "app/storage.py" file...

# saving and loading the user's reading list, settings, and reading log
# (as CSV and JSON files in the "data" folder, which is in the .gitignore so it never goes to github)

# 1. IMPORTS AT THE TOP

import csv
import json
import os
from datetime import date, timedelta

from app.books import GENRES

# 2. FOLLOWED BY ANY CONSTANTS

BOOK_COLUMNS = ["key", "title", "author", "year", "pages", "pages_estimated", "rating", "num_ratings",
                "cover_id", "subjects"]

DEFAULT_SETTINGS = {
    "minutes_per_day": 30,
    "minutes_per_page": 1.5,
    "goal_books": 4,
    "goal_days": 45,  # the default goal date is 45 days from today
    "favorite_genres": [],  # none picked yet
}

# 3. FUNCTIONS


def on_website():
    """
    On the public website we set WEBSITE_MODE to "true" (in the "Secrets" box on Streamlit Community Cloud).
    Then each visitor's data only stays in their own browser tab, instead of everyone sharing the same files.

    Returns: (bool) whether the app is running as the public website
    """
    return os.getenv("WEBSITE_MODE", default="false").lower() == "true"


def data_dir():
    # the folder we save to (the tests change this with the DATA_DIR environment variable,
    # so they don't touch your real data)
    folder = os.getenv("DATA_DIR", default="data")
    os.makedirs(folder, exist_ok=True)
    return folder


def data_filepath(filename):
    return os.path.join(data_dir(), filename)


def to_number(value, number_type=int):
    # values come back from a CSV file as strings, and missing values come back as ""
    if value in ("", None):
        return None
    return number_type(float(value))


def save_reading_list(reading_list):
    """
    Params: reading_list (list of dict) the books, in reading order
    """
    if on_website():
        return  # not saving to a file that every visitor would share
    with open(data_filepath("reading_list.csv"), "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=BOOK_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for book in reading_list:
            row = dict(book)
            row["subjects"] = "|".join(book.get("subjects", []))  # a list doesn't fit in one CSV cell
            writer.writerow(row)


def load_reading_list():
    """
    Returns: (list of dict) the saved books, or an empty list if nothing has been saved yet
    """
    if on_website():
        return []
    filepath = data_filepath("reading_list.csv")
    if not os.path.isfile(filepath):
        return []

    reading_list = []
    with open(filepath, newline="") as file:
        for row in csv.DictReader(file):
            reading_list.append({
                "key": row["key"],
                "title": row["title"],
                "author": row["author"],
                "year": to_number(row["year"]),
                "pages": to_number(row["pages"]),
                "pages_estimated": row["pages_estimated"] == "True",
                "rating": to_number(row["rating"], float),
                "num_ratings": to_number(row["num_ratings"]) or 0,
                "cover_id": to_number(row["cover_id"]),
                "subjects": row["subjects"].split("|") if row["subjects"] else [],
            })
    return reading_list


def save_settings(settings):
    """
    Params: settings (dict) like {"minutes_per_day": 30, "minutes_per_page": 1.5, "goal_books": 4,
        "goal_date": date(2027, 1, 21), "favorite_genres": ["Fantasy"]}
    """
    if on_website():
        return
    settings_to_save = dict(settings)
    settings_to_save["goal_date"] = settings["goal_date"].isoformat()  # dates can't go in JSON directly
    with open(data_filepath("settings.json"), "w") as file:
        json.dump(settings_to_save, file, indent=2)


def load_settings():
    """
    Returns: (dict) the saved settings, using the defaults for anything that hasn't been saved
    """
    settings = {
        "minutes_per_day": DEFAULT_SETTINGS["minutes_per_day"],
        "minutes_per_page": DEFAULT_SETTINGS["minutes_per_page"],
        "goal_books": DEFAULT_SETTINGS["goal_books"],
        "goal_date": date.today() + timedelta(days=DEFAULT_SETTINGS["goal_days"]),
        "favorite_genres": list(DEFAULT_SETTINGS["favorite_genres"]),
    }

    if on_website():
        return settings
    filepath = data_filepath("settings.json")
    if os.path.isfile(filepath):
        with open(filepath) as file:
            saved = json.load(file)
        for setting_name in ["minutes_per_day", "minutes_per_page", "goal_books"]:
            if setting_name in saved:
                settings[setting_name] = saved[setting_name]
        if "goal_date" in saved:
            settings["goal_date"] = date.fromisoformat(saved["goal_date"])
        # only keeping genres that are still in our list (in case we rename one later)
        for genre in saved.get("favorite_genres", []):
            if genre in GENRES:
                settings["favorite_genres"].append(genre)

    return settings


def save_log(log):
    """
    Params: log (dict) minutes read on each date, like {date(2026, 12, 7): 30}
    """
    if on_website():
        return
    with open(data_filepath("reading_log.csv"), "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "minutes"])
        for day in sorted(log.keys()):
            writer.writerow([day.isoformat(), log[day]])


def load_log():
    """
    Returns: (dict) the saved reading log, like {date(2026, 12, 7): 30}, or {} if nothing is saved yet
    """
    if on_website():
        return {}
    filepath = data_filepath("reading_log.csv")
    if not os.path.isfile(filepath):
        return {}

    log = {}
    with open(filepath, newline="") as file:
        for row in csv.DictReader(file):
            log[date.fromisoformat(row["date"])] = int(row["minutes"])
    return log


def log_minutes(log, day, minutes):
    """
    Adds (or replaces) the minutes read on a certain day.

    Params:
        log (dict) the reading log
        day (date) the day they read
        minutes (int) between 0 and 600
    """
    if minutes < 0 or minutes > 600:
        raise ValueError("Minutes read needs to be between 0 and 600.")
    if day > date.today():
        raise ValueError("You can't log reading for a day in the future.")
    log[day] = int(minutes)
