# this is the "test/planner_test.py" file...

from datetime import date, timedelta

import pytest

from app.planner import (pages_per_day, hours_to_read, add_book, remove_book, plan_schedule,
                         check_goal, streak_stats, log_summary, log_entries, books_this_week, nice_date,
                         days_text, books_text)

START = date(2026, 12, 7)

# a small made up reading list (the real books and page counts from our notebook)
READING_LIST = [
    {"key": "/works/1", "title": "Project Hail Mary", "author": "Andy Weir", "pages": 496},
    {"key": "/works/2", "title": "The Hobbit", "author": "J.R.R. Tolkien", "pages": 310},
    {"key": "/works/3", "title": "Educated", "author": "Tara Westover", "pages": 384},
    {"key": "/works/4", "title": "Atomic Habits", "author": "James Clear", "pages": 322},
]


def make_log(minutes_list, today=START):
    # turns a list of minutes (oldest first, today last) into a log like {date: minutes}
    log = {}
    for i in range(len(minutes_list)):
        log[today - timedelta(days=len(minutes_list) - 1 - i)] = minutes_list[i]
    return log


def test_nice_date():
    assert nice_date(START) == "Dec 7, 2026"
    assert nice_date(date(2027, 2, 22)) == "Feb 22, 2027"


def test_days_text():
    assert days_text(1) == "1 day"
    assert days_text(0) == "0 days"
    assert days_text(20) == "20 days"


def test_books_text():
    assert books_text(1) == "1 book"
    assert books_text(4) == "4 books"


def test_pages_per_day():
    assert pages_per_day(30, 1.5) == 20
    assert pages_per_day(60, 2) == 30
    assert pages_per_day(5, 5) == 1
    assert pages_per_day(1, 5) == 1  # never less than 1 page a day


def test_pages_per_day_invalid():
    with pytest.raises(ValueError):
        pages_per_day(0, 1.5)
    with pytest.raises(ValueError):
        pages_per_day(30, 0)


def test_hours_to_read():
    assert hours_to_read(496, 1.5) == 12.4
    assert hours_to_read(60, 1) == 1.0


def test_add_book():
    reading_list = []
    assert add_book(reading_list, READING_LIST[0]) is True
    assert add_book(reading_list, READING_LIST[1]) is True
    assert [book["title"] for book in reading_list] == ["Project Hail Mary", "The Hobbit"]

    # adding the same book again doesn't make a duplicate
    assert add_book(reading_list, READING_LIST[0]) is False
    assert len(reading_list) == 2


def test_remove_book():
    reading_list = list(READING_LIST)
    assert remove_book(reading_list, "/works/2") is True
    assert [book["key"] for book in reading_list] == ["/works/1", "/works/3", "/works/4"]
    assert remove_book(reading_list, "/works/not-here") is False
    assert len(reading_list) == 3


def test_plan_schedule():
    schedule = plan_schedule(READING_LIST, 30, 1.5, START)  # 20 pages a day
    assert len(schedule) == 4

    first = schedule[0]
    assert first["title"] == "Project Hail Mary"
    assert first["days"] == 25  # 496 / 20 = 24.8, rounded up
    assert first["start"] == date(2026, 12, 7)
    assert first["finish"] == date(2026, 12, 31)
    assert first["hours_to_read"] == 12.4

    # the next book starts the day after the last one finishes
    second = schedule[1]
    assert second["days"] == 16
    assert second["start"] == date(2027, 1, 1)
    assert second["finish"] == date(2027, 1, 16)

    assert schedule[-1]["finish"] == date(2027, 2, 22)


def test_plan_schedule_empty_list():
    assert plan_schedule([], 30, 1.5, START) == []


def test_goal_behind():
    results = check_goal(READING_LIST, 30, 1.5, START, 4, START + timedelta(days=45))
    assert results["books"] == 4
    assert results["pages"] == 1512
    assert results["days_available"] == 46
    assert results["finish_date"] == date(2027, 2, 22)
    assert results["on_track"] is False
    assert results["days_difference"] == 32  # finishes 32 days after the goal date
    assert results["minutes_needed"] == 50  # 1512 pages * 1.5 minutes / 46 days = 49.3, rounded up


def test_goal_on_track():
    results = check_goal(READING_LIST, 30, 1.5, START, 2, START + timedelta(days=60))
    assert results["books"] == 2
    assert results["on_track"] is True
    assert results["finish_date"] == date(2027, 1, 16)
    assert results["days_difference"] == 20  # days to spare (Jan 16 to Feb 5)


def test_goal_with_more_books_than_list():
    # a goal of 10 books only counts the 4 we have
    results = check_goal(READING_LIST, 30, 1.5, START, 10, START + timedelta(days=200))
    assert results["books"] == 4


def test_goal_empty_list():
    assert check_goal([], 30, 1.5, START, 4, START + timedelta(days=45)) is None


def test_goal_invalid():
    with pytest.raises(ValueError):
        check_goal(READING_LIST, 30, 1.5, START, 0, START + timedelta(days=45))
    with pytest.raises(ValueError):
        check_goal(READING_LIST, 30, 1.5, START, 4, START - timedelta(days=1))


def test_streaks():
    # the sample log from our notebook (today is last, and nothing logged yet today)
    log = make_log([30, 25, 0, 40, 30, 35, 30, 0, 0, 20, 30, 45, 30, 25, 30, 35, 40, 30, 20, 30, 0])
    assert streak_stats(log, today=START) == {"current": 11, "longest": 11}


def test_streak_today_doesnt_break_it():
    # read the last 3 days, nothing yet today: still a 3 day streak
    log = make_log([20, 20, 20, 0])
    assert streak_stats(log, today=START)["current"] == 3

    # once they read today it goes up to 4
    log[START] = 15
    assert streak_stats(log, today=START)["current"] == 4


def test_streak_minimum():
    # 5 minutes doesn't count (less than the 10 minute minimum), and it breaks the streak
    log = make_log([30, 30, 5, 30, 30])
    assert streak_stats(log, today=START) == {"current": 2, "longest": 2}


def test_streak_with_gaps_in_log():
    # days with nothing logged at all (missing from the log) also break the streak
    log = {
        START - timedelta(days=10): 30,
        START - timedelta(days=9): 30,
        START - timedelta(days=8): 30,
        START - timedelta(days=1): 30,
    }
    assert streak_stats(log, today=START) == {"current": 1, "longest": 3}


def test_streak_empty_log():
    assert streak_stats({}, today=START) == {"current": 0, "longest": 0}


def test_log_summary():
    log = make_log([30, 25, 0, 40])
    assert log_summary(log, 30) == {"days_logged": 4, "total_minutes": 95, "goal_days": 2}
    assert log_summary({}, 30) == {"days_logged": 0, "total_minutes": 0, "goal_days": 0}


def test_log_entries():
    log = {date(2026, 12, 5): 40, date(2026, 12, 7): 5, date(2026, 12, 6): 15}
    rows = log_entries(log, 30)
    # newest first
    assert [row["date"] for row in rows] == [date(2026, 12, 7), date(2026, 12, 6), date(2026, 12, 5)]
    assert rows[0] == {"date": date(2026, 12, 7), "minutes": 5, "hit_goal": False, "counts_for_streak": False}
    assert rows[1]["hit_goal"] is False and rows[1]["counts_for_streak"] is True
    assert rows[2]["hit_goal"] is True
    assert log_entries({}, 30) == []


def test_books_this_week():
    schedule = plan_schedule(READING_LIST, 30, 1.5, START)
    # first week: only Project Hail Mary (Dec 7 - Dec 31)
    assert [book["title"] for book in books_this_week(schedule, today=START)] == ["Project Hail Mary"]

    # the week of Dec 28 has the end of Project Hail Mary and the start of The Hobbit
    titles = [book["title"] for book in books_this_week(schedule, today=date(2026, 12, 28))]
    assert titles == ["Project Hail Mary", "The Hobbit"]
