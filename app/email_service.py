# this is the "app/email_service.py" file...

# building and sending the weekly reading email
# we send it from a gmail account, using an "app password" (see the README for how to get one)

# 1. IMPORTS AT THE TOP

import os
import smtplib
from datetime import date, timedelta
from email.message import EmailMessage
from html import escape

from dotenv import load_dotenv

from app.books import recommend, book_details, BookSearchError
from app.planner import plan_schedule, books_this_week, pages_per_day, streak_stats, nice_date, days_text
from app.storage import load_reading_list, load_settings, load_log

load_dotenv()  # reads the GMAIL_ADDRESS and GMAIL_APP_PASSWORD from the ".env" file

# 2. FOLLOWED BY ANY CONSTANTS

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 465  # the port gmail uses for SSL


class EmailError(Exception):
    """Raised when the email can't be sent (missing credentials, wrong password, no connection)."""


# 3. FUNCTIONS


def build_weekly_email(reading_list, log, minutes_per_day, minutes_per_page, recommendation=None, today=None):
    """
    Writes the weekly email: the books to read this week, the daily target, the streak, and a recommendation.

    Params:
        reading_list (list of dict) the user's books
        log (dict) the reading log, like {date(2026, 12, 7): 30}
        minutes_per_day (int), minutes_per_page (float) the user's settings
        recommendation (dict) optional, a book from recommend() to put at the bottom
        today (date) defaults to today (it's a parameter so the tests can pick a date)

    Returns: (str, str) the subject and the html content of the email
    """
    if today is None:
        today = date.today()
    week_end = today + timedelta(days=6)

    subject = f"Your reading plan for the week of {nice_date(today)}"

    # using escape() on anything that comes from open library, in case a title has characters like < or &
    html = "<h2>📚 Your Reading Week</h2>"
    html += (f"<p>Your daily target: <b>{minutes_per_day} minutes</b> "
             f"(about {pages_per_day(minutes_per_day, minutes_per_page)} pages) a day.</p>")

    schedule = plan_schedule(reading_list, minutes_per_day, minutes_per_page, today)
    this_week = books_this_week(schedule, today=today)
    if len(this_week) == 0:
        html += "<p>Your reading list is empty. Add some books in the app and we'll make you a plan!</p>"
    else:
        html += "<h3>This week's books</h3><ul>"
        for book in this_week:
            html += f"<li><b>{escape(book['title'])}</b> by {escape(book['author'])}: "
            html += f"{nice_date(book['start'])} to {nice_date(book['finish'])}"
            if book["finish"] <= week_end:
                html += " (you'll finish it this week! 🎉)"
            html += "</li>"
        html += "</ul>"

    current_streak = streak_stats(log, today=today)["current"]
    if current_streak > 0:
        html += f"<p>🔥 You've read <b>{days_text(current_streak)} in a row</b>. Keep the streak going!</p>"
    else:
        html += "<p>🔥 Read at least 10 minutes today to start a new reading streak!</p>"

    if recommendation:
        html += "<h3>💡 Something new to try</h3>"
        html += f"<p><b>{escape(recommendation['title'])}</b><br>{escape(book_details(recommendation))}</p>"

    return subject, html


def send_email(recipient, subject, html):
    """
    Sends an email from the gmail account in the ".env" file.

    Params:
        recipient (str) the email address to send to, like "someone@georgetown.edu"
        subject (str) the subject line
        html (str) the content of the email
    """
    recipient = recipient.strip()
    # a simple check (not perfect, but it catches typos like a missing @)
    if "@" not in recipient or "." not in recipient.split("@")[-1]:
        raise ValueError("Please enter a valid email address.")

    # getting these here (instead of at the top) so the tests can change them
    sender = os.getenv("GMAIL_ADDRESS")
    password = os.getenv("GMAIL_APP_PASSWORD")
    if password:
        password = password.replace(" ", "")  # google shows the app password with spaces, like "abcd efgh ijkl mnop"
    if not sender or not password:
        raise EmailError("Email isn't set up yet. Add GMAIL_ADDRESS and GMAIL_APP_PASSWORD to the .env file "
                         "(see the README).")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(html, subtype="html")

    try:
        with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, timeout=15) as server:
            server.login(sender, password)
            server.send_message(message)
    except smtplib.SMTPAuthenticationError as err:
        raise EmailError("Gmail didn't accept the login. Check the app password in the .env file.") from err
    except (smtplib.SMTPException, OSError) as err:
        raise EmailError("Couldn't send the email. Please try again in a minute.") from err


def first_recommendation(reading_list, favorite_genres=None):
    """
    Returns: (dict) one recommended book in the user's top genre, or None if we couldn't find one
    """
    try:
        recs = recommend(reading_list, favorite_genres, top_genres=1, per_genre=1)  # only 1 search, so it's quick
    except BookSearchError:
        return None  # the email still works without a recommendation
    if len(recs) == 0:
        return None
    return recs[0]


# 4. MAIN CONDITIONAL

if __name__ == "__main__":

    reading_list = load_reading_list()
    settings = load_settings()

    subject, html = build_weekly_email(reading_list, load_log(), settings["minutes_per_day"],
                                       settings["minutes_per_page"],
                                       first_recommendation(reading_list, settings["favorite_genres"]))
    print("SUBJECT:", subject)
    print(html)

    recipient = input("Send it to which email address? (leave blank to skip): ")
    if recipient:
        send_email(recipient, subject, html)
        print("Sent!")
