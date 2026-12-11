# this is the "app/planner.py" file...

# the planning logic: turning minutes a day into a reading schedule, checking a reading goal,
# and calculating reading streaks

# 1. IMPORTS AT THE TOP

import math
from datetime import date, timedelta

# 2. FOLLOWED BY ANY CONSTANTS

STREAK_MINIMUM = 10  # minutes you need to read for a day to count toward your streak

# 3. FUNCTIONS


def nice_date(day):
    """
    Returns: (str) a date that's easy to read, like "Dec 7, 2026"
    """
    return f"{day:%b} {day.day}, {day.year}"


def days_text(number):
    """
    Returns: (str) like "1 day" or "5 days"
    """
    if number == 1:
        return "1 day"
    return f"{number} days"


def books_text(number):
    """
    Returns: (str) like "1 book" or "4 books"
    """
    if number == 1:
        return "1 book"
    return f"{number} books"


def pages_per_day(minutes_per_day, minutes_per_page):
    """
    Converts minutes a day into pages a day, using the reader's speed.

    Params:
        minutes_per_day (int) like 30
        minutes_per_page (float) like 1.5

    Returns: (int) like 20 (always at least 1, so the schedule can't take forever)
    """
    if minutes_per_day <= 0 or minutes_per_page <= 0:
        raise ValueError("Minutes per day and minutes per page need to be more than zero.")
    return max(1, round(minutes_per_day / minutes_per_page))


def hours_to_read(pages, minutes_per_page):
    """
    Returns: (float) how many hours a book takes to read, like 12.4
    """
    return round(pages * minutes_per_page / 60, 1)


def add_book(reading_list, book):
    """
    Adds a book to the end of the reading list (unless it's already on there).

    Params:
        reading_list (list of dict) the current list
        book (dict) the book to add (needs a "key")

    Returns: (bool) True if it was added, False if it was already on the list
    """
    for existing_book in reading_list:
        if existing_book["key"] == book["key"]:
            return False
    reading_list.append(book)
    return True


def remove_book(reading_list, key):
    """
    Removes the book with the given open library key from the reading list.

    Returns: (bool) True if a book was removed
    """
    for book in reading_list:
        if book["key"] == key:
            reading_list.remove(book)
            return True
    return False


def plan_schedule(reading_list, minutes_per_day, minutes_per_page, start_date):
    """
    Figures out when the user will start and finish each book, reading them in order.

    Params:
        reading_list (list of dict) books with "title", "author", and "pages"
        minutes_per_day (int) like 30
        minutes_per_page (float) like 1.5
        start_date (date) the day they start reading

    Returns: (list of dict) one dict per book, with "days", "start", "finish", and "hours_to_read"
    """
    daily_pages = pages_per_day(minutes_per_day, minutes_per_page)

    schedule = []
    current_day = start_date
    for book in reading_list:
        # rounding up since you can't read part of a day (310 pages / 20 a day = 15.5, so 16 days)
        days_needed = math.ceil(book["pages"] / daily_pages)
        finish_day = current_day + timedelta(days=days_needed - 1)

        schedule.append({
            "key": book["key"],
            "title": book["title"],
            "author": book["author"],
            "pages": book["pages"],
            "hours_to_read": hours_to_read(book["pages"], minutes_per_page),
            "days": days_needed,
            "start": current_day,
            "finish": finish_day,
        })
        current_day = finish_day + timedelta(days=1)  # the next book starts the day after

    return schedule


def check_goal(reading_list, minutes_per_day, minutes_per_page, start_date, goal_books, goal_date):
    """
    Checks if the user will finish their goal number of books by the goal date.

    Params:
        reading_list (list of dict) the reading list (the first goal_books books count toward the goal)
        minutes_per_day (int), minutes_per_page (float), start_date (date) same as plan_schedule
        goal_books (int) how many books they want to finish, like 4
        goal_date (date) the date they want to finish by

    Returns: (dict) the results, like {"on_track": False, "days_difference": 32, "minutes_needed": 50, ...}
        or None if the reading list is empty
    """
    if goal_books < 1:
        raise ValueError("The goal needs to be at least 1 book.")
    if goal_date < start_date:
        raise ValueError("The goal date can't be in the past.")

    goal_list = reading_list[0:goal_books]
    if len(goal_list) == 0:
        return None

    total_pages = 0
    for book in goal_list:
        total_pages += book["pages"]

    days_available = (goal_date - start_date).days + 1  # +1 so the goal day counts too
    goal_schedule = plan_schedule(goal_list, minutes_per_day, minutes_per_page, start_date)
    finish_date = goal_schedule[-1]["finish"]  # when the last goal book gets finished

    return {
        "books": len(goal_list),
        "pages": total_pages,
        "hours": hours_to_read(total_pages, minutes_per_page),
        "days_available": days_available,
        "finish_date": finish_date,
        "on_track": finish_date <= goal_date,
        "days_difference": abs((goal_date - finish_date).days),  # days to spare, or days behind
        "minutes_needed": math.ceil(total_pages * minutes_per_page / days_available),
    }


def streak_stats(log, today=None, minimum=STREAK_MINIMUM):
    """
    Calculates the current streak and the longest streak from a reading log.

    Params:
        log (dict) minutes read on each date, like {date(2026, 12, 7): 30}
        today (date) defaults to today (it's a parameter so the tests can pick a date)
        minimum (int) minutes needed for a day to count

    Returns: (dict) like {"current": 5, "longest": 9}
    """
    if today is None:
        today = date.today()

    # current streak: counting backwards from today
    day = today
    # if they haven't read yet today, start from yesterday (the day isn't over so it shouldn't break the streak)
    if log.get(day, 0) < minimum:
        day = day - timedelta(days=1)

    current = 0
    while log.get(day, 0) >= minimum:
        current += 1
        day = day - timedelta(days=1)

    # longest streak: going through every day in order and keeping track of the longest run
    # (using the day before to check for gaps, since days with nothing logged aren't in the log)
    longest = 0
    run = 0
    previous_day = None
    for day in sorted(log.keys()):
        if log[day] < minimum:
            run = 0
        elif previous_day is not None and day - previous_day == timedelta(days=1):
            run += 1
        else:
            run = 1  # starting a new run (first day, or there was a gap in the log)
        if run > longest:
            longest = run
        previous_day = day

    return {"current": current, "longest": longest}


def log_summary(log, minutes_per_day):
    """
    Totals for the reading log.

    Returns: (dict) like {"days_logged": 21, "total_minutes": 525, "goal_days": 13}
    """
    goal_days = 0
    for minutes in log.values():
        if minutes >= minutes_per_day:
            goal_days += 1

    return {
        "days_logged": len(log),
        "total_minutes": sum(log.values()),
        "goal_days": goal_days,
    }


def log_entries(log, minutes_per_day, minimum=STREAK_MINIMUM):
    """
    Turns the reading log into rows for the table in the Reading Log tab.

    Params:
        log (dict) minutes read on each date, like {date(2026, 12, 7): 30}
        minutes_per_day (int) the user's daily goal
        minimum (int) minutes needed for a day to count toward the streak

    Returns: (list of dict) one row per day logged, newest first,
        like [{"date": date(2026, 12, 7), "minutes": 30, "hit_goal": True, "counts_for_streak": True}]
    """
    rows = []
    for day in sorted(log.keys(), reverse=True):
        rows.append({
            "date": day,
            "minutes": log[day],
            "hit_goal": log[day] >= minutes_per_day,
            "counts_for_streak": log[day] >= minimum,
        })
    return rows


def books_this_week(schedule, today=None):
    """
    Returns: (list of dict) the books in the schedule that the user is reading in the next 7 days
    """
    if today is None:
        today = date.today()
    week_end = today + timedelta(days=6)

    this_week = []
    for book in schedule:
        # it overlaps with this week if it starts before the week ends and isn't finished before today
        if book["start"] <= week_end and book["finish"] >= today:
            this_week.append(book)
    return this_week
