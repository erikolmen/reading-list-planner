# this is the "test/streamlit_app_test.py" file...

# testing the web interface, using streamlit's built-in testing tool. see:
# ... https://docs.streamlit.io/develop/api-reference/app-testing

# every test uses the "data_folder" fixture (so it starts with no saved data and doesn't touch the
# real data folder), and the ones that search use the "fake_api" fixture (so no internet is needed)

from datetime import date, timedelta

from streamlit.testing.v1 import AppTest

from app.books import parse_book
from app.storage import save_reading_list, load_reading_list, load_log, load_settings
from conftest import load_mock_data

HAIL_MARY_BOOK = parse_book(load_mock_data("search_hail_mary.json")["docs"][0])


def start_app():
    app = AppTest.from_file("../streamlit_app.py", default_timeout=30)
    app.run()
    assert not app.exception
    return app


def click(app, label):
    # clicks the first button with this label, then reruns the page
    for button in app.button:
        if button.label == label:
            button.click().run()
            return app
    raise AssertionError(f"No button labeled {label}")


def search(app, query):
    app.text_input[0].input(query)
    return click(app, "Search")


def all_text(elements):
    text = ""
    for element in elements:
        text += str(element.value) + "\n"
    return text


def test_app_loads(data_folder):
    app = start_app()
    assert app.title[0].value == "📚 Reading List Planner"
    assert "Your reading list is empty" in all_text(app.info)
    assert "No reading logged yet" in all_text(app.info)
    assert "Reading Log" in all_text(app.markdown)  # in the "How it works" section
    assert app.expander[0].label == "ℹ️ How it works"

    # default settings in the sidebar
    assert app.slider(key="minutes_per_day").value == 30
    assert app.number_input(key="minutes_per_page").value == 1.5


def test_search_and_add_book(data_folder, fake_api):
    app = search(start_app(), "project hail mary")
    assert not app.exception
    assert "**Project Hail Mary**" in all_text(app.markdown)
    assert fake_api.calls[0]["q"] == "project hail mary"

    # adding the first result saves it to the reading list file
    app.button(key=f"add_search_{HAIL_MARY_BOOK['key']}").click().run()
    saved = load_reading_list()
    assert len(saved) == 1
    assert saved[0]["title"] == "Project Hail Mary"

    # now it says it's on the list instead of showing the add button again
    assert app.button(key=f"add_search_{HAIL_MARY_BOOK['key']}").label == "✓ On your list"


def test_empty_search(data_folder, fake_api):
    app = search(start_app(), "   ")
    assert "Please enter a title or author" in all_text(app.warning)
    assert len(fake_api.calls) == 0


def test_no_results(data_folder, fake_api):
    fake_api.respond_with({"numFound": 0, "docs": []})
    app = search(start_app(), "xqzzvvbnm")
    assert "No books found" in all_text(app.warning)


def test_api_down(data_folder, fake_api, connection_error):
    fake_api.respond_with(connection_error)
    app = search(start_app(), "the hobbit")
    assert "Couldn't reach Open Library" in all_text(app.warning)


def test_plan_tab(data_folder):
    save_reading_list([HAIL_MARY_BOOK])
    app = start_app()
    assert "Reading Schedule" in all_text(app.subheader)
    assert app.metric[0].value == "1"  # books on the list
    assert app.metric[1].value == "12.4"  # hours of reading (496 pages * 1.5 minutes)

    # one 496 page book at 20 pages a day takes 25 days, so the default 45 day goal is on track
    assert "You're on track" in all_text(app.success)

    # reading only 5 minutes a day puts the user behind
    app.slider(key="minutes_per_day").set_value(5).run()
    assert "You'd need about" in all_text(app.warning)


def test_goal_date_in_the_past(data_folder):
    save_reading_list([HAIL_MARY_BOOK])
    app = start_app()
    app.date_input(key="goal_date").set_value(date.today() - timedelta(days=1)).run()
    assert "The goal date can't be in the past. Change the goal in the sidebar." in all_text(app.error)
    assert "Reading Schedule" in all_text(app.subheader)  # the rest of the plan still shows


def test_remove_book(data_folder):
    save_reading_list([HAIL_MARY_BOOK])
    app = start_app()
    app.button(key=f"remove_{HAIL_MARY_BOOK['key']}").click().run()
    assert load_reading_list() == []
    assert "Your reading list is empty" in all_text(app.info)


def test_log_reading(data_folder):
    app = start_app()
    app.number_input(key="log_minutes").set_value(25)
    click(app, "Log reading")
    assert load_log() == {date.today(): 25}
    assert "1 day 🔥" in [metric.value for metric in app.metric]

    # the log table shows the day we just logged
    log_table = app.dataframe[0].value
    assert log_table["Minutes read"][0] == 25
    assert log_table["Hit daily goal"][0] == ""  # 25 is less than the default goal of 30
    assert log_table["Counts for streak"][0] == "✅"


def test_x_days_tab(data_folder, fake_api):
    fake_api.respond_with("search_scifi_short.json")
    app = start_app()
    app.selectbox[0].set_value("Science Fiction")
    click(app, "Find books")
    assert not app.exception
    assert 'subject:"science fiction"' in fake_api.calls[0]["q"]
    assert "up to **140 pages**" in all_text(app.markdown)  # 7 days x 30 minutes a day (the default) / 1.5
    assert "**The Hitchhiker's Guide to the Galaxy**" in all_text(app.markdown)


def test_for_you_tab(data_folder, fake_api):
    fake_api.respond_with("search_scifi_short.json")
    save_reading_list([HAIL_MARY_BOOK])
    app = start_app()
    assert "the books on your list: **Science Fiction**" in all_text(app.markdown)
    click(app, "Get recommendations")
    assert not app.exception
    assert "Because you like Science Fiction" in all_text(app.caption)


def test_for_you_tab_empty_list(data_folder):
    app = start_app()
    assert "Pick some genres you like in the sidebar" in all_text(app.info)


def test_favorite_genres(data_folder, fake_api):
    fake_api.respond_with("search_scifi_short.json")
    app = start_app()
    app.multiselect(key="favorite_genres").select("Fantasy").run()
    assert load_settings()["favorite_genres"] == ["Fantasy"]  # saved

    # the For You tab works now, even with an empty reading list
    assert "**Fantasy**" in all_text(app.markdown)
    click(app, "Get recommendations")
    assert 'subject:"fantasy"' in fake_api.calls[0]["q"]
    assert "Because you like Fantasy" in all_text(app.caption)

    # and the X days finder starts on their favorite genre
    assert app.selectbox[0].value == "Fantasy"


def test_weekly_email_tab(data_folder, fake_api, fake_gmail):
    fake_api.respond_with("search_scifi_short.json")
    save_reading_list([HAIL_MARY_BOOK])
    app = start_app()
    app.text_input(key="email_to").input("reader@georgetown.edu")
    click(app, "📧 Send email")
    assert not app.exception
    assert "Sent! Check reader@georgetown.edu" in all_text(app.success)

    message = fake_gmail.sent[0]
    assert message["To"] == "reader@georgetown.edu"
    assert "<b>Project Hail Mary</b>" in message.get_content()
    assert "Something new to try" in message.get_content()


def test_weekly_email_bad_address(data_folder, fake_gmail):
    app = start_app()
    app.text_input(key="email_to").input("reader@georgetown")
    click(app, "📧 Send email")
    assert "Please enter a valid email address" in all_text(app.error)
    assert fake_gmail.sent == []


def test_weekly_email_not_set_up(data_folder, fake_gmail, monkeypatch):
    monkeypatch.delenv("GMAIL_ADDRESS")
    app = start_app()
    app.text_input(key="email_to").input("reader@georgetown.edu")
    click(app, "📧 Send email")
    assert "Email isn't set up yet" in all_text(app.error)


def test_website_mode(data_folder, fake_gmail, monkeypatch):
    monkeypatch.setenv("WEBSITE_MODE", "true")
    app = start_app()
    assert "only kept while this tab is open" in all_text(app.markdown)

    # the app still works for this visitor...
    app.number_input(key="log_minutes").set_value(25)
    click(app, "Log reading")
    assert "1 day 🔥" in [metric.value for metric in app.metric]
    # ...but nothing gets saved to a file that other visitors would see
    assert list(data_folder.iterdir()) == []

    # and there's no send button, so nobody can send emails from our account
    labels = [button.label for button in app.button]
    assert "📧 Send email" not in labels
    assert "sending is turned off on the website" in all_text(app.info)
