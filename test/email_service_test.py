# this is the "test/email_service_test.py" file...

# these tests use the "fake_gmail" fixture from conftest.py, so they don't send real emails

from datetime import date, timedelta
import smtplib

import pytest

from app.books import parse_book
from app.email_service import build_weekly_email, send_email, first_recommendation, EmailError
from conftest import load_mock_data

TODAY = date(2026, 12, 7)

READING_LIST = [
    {"key": "/works/1", "title": "Project Hail Mary", "author": "Andy Weir", "pages": 496},
    {"key": "/works/2", "title": "The Hobbit", "author": "J.R.R. Tolkien", "pages": 310},
]

# read 30 minutes on each of the last 3 days
LOG = {TODAY - timedelta(days=1): 30, TODAY - timedelta(days=2): 30, TODAY - timedelta(days=3): 30}


def test_build_weekly_email():
    subject, html = build_weekly_email(READING_LIST, LOG, 30, 1.5, today=TODAY)
    assert subject == "Your reading plan for the week of Dec 7, 2026"
    assert "<b>30 minutes</b> (about 20 pages) a day" in html
    assert "You've read <b>3 days in a row</b>" in html

    # only Project Hail Mary is this week (Dec 7 - Dec 31), and it doesn't finish this week
    assert "<b>Project Hail Mary</b> by Andy Weir: Dec 7, 2026 to Dec 31, 2026" in html
    assert "The Hobbit" not in html
    assert "finish it this week" not in html
    assert "Something new to try" not in html  # no recommendation was given


def test_build_weekly_email_finishing_a_book():
    # a short book gets finished this week, so the next book starts this week too
    reading_list = [{"key": "/works/3", "title": "Animal Farm", "author": "George Orwell", "pages": 100}]
    _, html = build_weekly_email(reading_list + READING_LIST, {}, 30, 1.5, today=TODAY)
    assert "Animal Farm</b> by George Orwell: Dec 7, 2026 to Dec 11, 2026 (you'll finish it this week! 🎉)" in html
    assert "Project Hail Mary" in html
    assert "Read at least 10 minutes today to start a new reading streak" in html  # empty log


def test_build_weekly_email_empty_list():
    _, html = build_weekly_email([], {}, 30, 1.5, today=TODAY)
    assert "Your reading list is empty" in html


def test_build_weekly_email_with_recommendation():
    book = parse_book(load_mock_data("search_scifi_short.json")["docs"][0])
    _, html = build_weekly_email(READING_LIST, LOG, 30, 1.5, recommendation=book, today=TODAY)
    assert "Something new to try" in html
    assert book["author"] in html


def test_build_weekly_email_escapes_titles():
    # a title with html characters in it shouldn't be able to mess up (or inject anything into) the email
    reading_list = [{"key": "/works/4", "title": "<script>Tom & Jerry</script>", "author": "Someone", "pages": 50}]
    _, html = build_weekly_email(reading_list, {}, 30, 1.5, today=TODAY)
    assert "<script>" not in html
    assert "&lt;script&gt;Tom &amp; Jerry" in html


def test_send_email(fake_gmail):
    send_email("  reader@georgetown.edu ", "Test Subject", "<p>Hello</p>")
    assert fake_gmail.server == "smtp.gmail.com"
    assert fake_gmail.logins == [("our.app@gmail.com", "fakeapppassword")]  # the spaces get taken out

    message = fake_gmail.sent[0]
    assert message["To"] == "reader@georgetown.edu"
    assert message["From"] == "our.app@gmail.com"
    assert message["Subject"] == "Test Subject"
    assert message.get_content_type() == "text/html"


def test_send_email_password_with_spaces(fake_gmail, monkeypatch):
    # google shows app passwords with spaces, so it's easy to paste them in that way
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "abcd efgh ijkl mnop")
    send_email("reader@georgetown.edu", "Test Subject", "<p>Hello</p>")
    assert fake_gmail.logins == [("our.app@gmail.com", "abcdefghijklmnop")]


def test_send_email_invalid_address(fake_gmail):
    for address in ["", "reader", "reader@georgetown"]:
        with pytest.raises(ValueError):
            send_email(address, "Test Subject", "<p>Hello</p>")
    assert fake_gmail.sent == []


def test_send_email_missing_credentials(fake_gmail, monkeypatch):
    monkeypatch.delenv("GMAIL_APP_PASSWORD")
    with pytest.raises(EmailError) as err:
        send_email("reader@georgetown.edu", "Test Subject", "<p>Hello</p>")
    assert "GMAIL_APP_PASSWORD" in str(err.value)
    assert fake_gmail.sent == []


def test_send_email_wrong_password(fake_gmail):
    fake_gmail.error = smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")
    with pytest.raises(EmailError) as err:
        send_email("reader@georgetown.edu", "Test Subject", "<p>Hello</p>")
    assert "app password" in str(err.value)


def test_first_recommendation(fake_api):
    fake_api.respond_with("search_scifi_short.json")
    book = parse_book(load_mock_data("search_hail_mary.json")["docs"][0])
    rec = first_recommendation([book])
    assert len(fake_api.calls) == 1  # only searching the top genre
    assert rec["because_you_like"] == "Science Fiction"

    # a genre the user picked comes before the genres on their list
    rec = first_recommendation([book], favorite_genres=["Fantasy"])
    assert rec["because_you_like"] == "Fantasy"


def test_first_recommendation_api_down(fake_api, connection_error):
    fake_api.respond_with(connection_error)
    book = parse_book(load_mock_data("search_hail_mary.json")["docs"][0])
    assert first_recommendation([book]) is None
