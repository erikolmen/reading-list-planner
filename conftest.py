# this is the "conftest.py" file...

# it helps pytest find and import code from the app directory
# (its existence in the root directory is what helps pytest locate the root of our project)

# we also put "fixtures" in here that all of our test files can use

import json
import os

import pytest
import requests

import app.books
import app.email_service

MOCK_DATA_DIR = os.path.join(os.path.dirname(__file__), "test", "mock_data")


def load_mock_data(filename):
    # these files are real responses we saved from the open library API
    with open(os.path.join(MOCK_DATA_DIR, filename)) as file:
        return json.load(file)


class FakeResponse:
    # acts like the response object that requests.get() returns

    def __init__(self, data):
        self.text = json.dumps(data)

    def raise_for_status(self):
        pass


class FakeOpenLibrary:
    # stands in for requests.get() so the tests don't use the internet (or depend on live data)

    def __init__(self):
        self.calls = []  # the params of every request, so tests can check what was asked for
        self.headers = []
        self.responses = [load_mock_data("search_hail_mary.json")]

    def respond_with(self, *responses):
        # each response can be a mock data filename, a dict, or an error to raise
        # (they're used in order, and the last one keeps repeating)
        self.responses = []
        for response in responses:
            if isinstance(response, str):
                response = load_mock_data(response)
            self.responses.append(response)

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append(params)
        self.headers.append(headers)
        index = min(len(self.calls), len(self.responses)) - 1
        response = self.responses[index]
        if isinstance(response, Exception):
            raise response
        return FakeResponse(response)


@pytest.fixture
def fake_api(monkeypatch):
    fake = FakeOpenLibrary()
    monkeypatch.setattr(app.books.requests, "get", fake.get)
    monkeypatch.setattr(app.books.time, "sleep", lambda seconds: None)  # don't actually wait in tests
    return fake


@pytest.fixture
def data_folder(monkeypatch, tmp_path):
    # saves to a temporary folder during the tests, so they don't touch the real "data" folder
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture
def connection_error():
    return requests.exceptions.ConnectionError("connection reset")


class FakeGmail:
    # stands in for smtplib.SMTP_SSL so the tests don't send real emails

    def __init__(self):
        self.logins = []
        self.sent = []
        self.error = None  # set this to an error to make the login fail

    def connect(self, server, port, timeout=None):
        # smtplib.SMTP_SSL(...) gets replaced with this, so it returns the fake server
        self.server = server
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def login(self, address, password):
        if self.error:
            raise self.error
        self.logins.append((address, password))

    def send_message(self, message):
        self.sent.append(message)


@pytest.fixture
def fake_gmail(monkeypatch):
    # pretend credentials, so the tests work the same with or without a real ".env" file
    monkeypatch.setenv("GMAIL_ADDRESS", "our.app@gmail.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "fake app password")
    fake = FakeGmail()
    monkeypatch.setattr(app.email_service.smtplib, "SMTP_SSL", fake.connect)
    return fake
