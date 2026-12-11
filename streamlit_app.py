# this is the "streamlit_app.py" file...

# the web interface for our app. run it with:
# streamlit run streamlit_app.py

# 1. IMPORTS AT THE TOP

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from app.books import (search_books, cover_url, book_details, recommend, books_i_can_finish, max_pages,
                       favorite_genres_first, is_on_list, BookSearchError, GENRES)
from app.email_service import build_weekly_email, send_email, first_recommendation, EmailError
from app.planner import (pages_per_day, add_book, remove_book, plan_schedule, check_goal,
                         streak_stats, log_summary, log_entries, nice_date, days_text, books_text,
                         STREAK_MINIMUM)
from app.storage import (load_reading_list, save_reading_list, load_settings, save_settings,
                         load_log, save_log, log_minutes, on_website)

# 2. PAGE SETUP AND SAVED DATA

st.set_page_config(page_title="Reading List Planner", page_icon="📚", layout="wide")

# loading the saved data once, when someone opens the app
# (st.session_state keeps things around while the page reruns after every click)
if "reading_list" not in st.session_state:
    st.session_state["reading_list"] = load_reading_list()
    st.session_state["log"] = load_log()
    for setting_name, value in load_settings().items():
        st.session_state[setting_name] = value

reading_list = st.session_state["reading_list"]
log = st.session_state["log"]

# 3. HELPER FUNCTIONS
# (the "on_click" callbacks run before the page reruns, so the page always shows the latest data)


def save_current_settings():
    save_settings({
        "minutes_per_day": st.session_state["minutes_per_day"],
        "minutes_per_page": st.session_state["minutes_per_page"],
        "goal_books": st.session_state["goal_books"],
        "goal_date": st.session_state["goal_date"],
        "favorite_genres": st.session_state["favorite_genres"],
    })


def add_to_list(book):
    if add_book(reading_list, book):
        save_reading_list(reading_list)
        st.toast(f"Added {book['title']} to your reading list!", icon="✅")
    else:
        st.toast(f"{book['title']} is already on your list.", icon="ℹ️")


def remove_from_list(book):
    remove_book(reading_list, book["key"])
    save_reading_list(reading_list)
    st.toast(f"Removed {book['title']} from your reading list.", icon="🗑️")


def save_reading():
    log_date = st.session_state["log_date"]
    minutes = st.session_state["log_minutes"]
    already_logged = log_date in log
    try:
        log_minutes(log, log_date, minutes)
        save_log(log)
        if already_logged:
            st.toast(f"Updated your reading log for {nice_date(log_date)} to {minutes} minutes.", icon="🔥")
        else:
            st.toast(f"Logged {minutes} minutes. Nice!", icon="🔥")
    except ValueError as err:
        st.session_state["log_error"] = str(err)


def weekly_email():
    # picking the recommended book once (it's a search, so we don't want to do it on every rerun),
    # and picking a new one if they added that book to their list since
    rec = st.session_state.get("email_rec")
    if "email_rec" not in st.session_state or (rec and is_on_list(rec, reading_list)):
        with st.spinner("Picking a book to recommend..."):
            st.session_state["email_rec"] = first_recommendation(reading_list, st.session_state["favorite_genres"])

    return build_weekly_email(reading_list, log, st.session_state["minutes_per_day"],
                              st.session_state["minutes_per_page"], st.session_state["email_rec"])


def show_goal_check():
    # the message at the top of the My Plan tab: on track (green) or behind (yellow)
    minutes_per_day = st.session_state["minutes_per_day"]
    try:
        goal = check_goal(reading_list, minutes_per_day, st.session_state["minutes_per_page"], date.today(),
                          st.session_state["goal_books"], st.session_state["goal_date"])
    except ValueError as err:
        st.error(f"{err} Change the goal in the sidebar.")
        return

    goal_text = f"**Goal: {books_text(goal['books'])} by {nice_date(st.session_state['goal_date'])}.** "
    if goal["on_track"]:
        st.success(goal_text + f"You're on track to finish on {nice_date(goal['finish_date'])}, "
                   f"with {days_text(goal['days_difference'])} to spare! 🎉")
    else:
        st.warning(goal_text + f"At {minutes_per_day} minutes a day you'd finish on "
                   f"{nice_date(goal['finish_date'])}, {days_text(goal['days_difference'])} late. "
                   f"You'd need about **{goal['minutes_needed']} minutes a day** to make it.")
    if goal["books"] < st.session_state["goal_books"]:
        st.caption(f"(You only have {books_text(goal['books'])} on your list, so the goal check uses those.)")


def show_book_card(book, button_key, reason=None):
    # one search result (or recommendation): cover, details, and an add button
    on_list = False
    for list_book in reading_list:
        if list_book["key"] == book["key"]:
            on_list = True

    with st.container(border=True):
        cover_column, info_column, button_column = st.columns([1, 5, 2])
        with cover_column:
            if cover_url(book["cover_id"]):
                st.image(cover_url(book["cover_id"]), width=70)
            else:
                st.markdown("## 📕")  # placeholder if there's no cover
        with info_column:
            st.markdown(f"**{book['title']}**")
            st.caption(book_details(book))
            if reason:
                st.caption(f"💡 Because you like {reason}")
        with button_column:
            if on_list:
                st.button("✓ On your list", key=button_key, disabled=True)
            else:
                st.button("➕ Add to list", key=button_key, on_click=add_to_list, args=(book,))


# 4. SIDEBAR (SETTINGS)

with st.sidebar:
    st.header("⚙️ Your Settings")
    st.slider("Minutes you can read per day", min_value=5, max_value=240, step=5,
              key="minutes_per_day", on_change=save_current_settings)
    st.number_input("Your reading speed (minutes per page)", min_value=0.5, max_value=5.0, step=0.1,
                    key="minutes_per_page", on_change=save_current_settings,
                    help="Most people read a page in about 1-2 minutes. Time yourself reading 5 pages and divide by 5.")

    daily_pages = pages_per_day(st.session_state["minutes_per_day"], st.session_state["minutes_per_page"])
    st.caption(f"That's about **{daily_pages} pages a day**.")

    st.subheader("🎯 Reading Goal")
    st.number_input("Number of books", min_value=1, max_value=100, step=1,
                    key="goal_books", on_change=save_current_settings)
    st.date_input("Finish by", key="goal_date", on_change=save_current_settings)

    st.subheader("❤️ Genres You Like")
    st.multiselect("Pick a few", list(GENRES.keys()), key="favorite_genres", on_change=save_current_settings,
                   placeholder="Choose genres",
                   help="We use these (and the genres of the books on your list) to recommend books.")

minutes_per_day = st.session_state["minutes_per_day"]
minutes_per_page = st.session_state["minutes_per_page"]
today = date.today()

# 5. MAIN PAGE

st.title("📚 Reading List Planner")
st.markdown("Tell us how much time you have to read each day, and we'll turn your reading list into a plan: "
            "when you'll start and finish each book, whether you'll hit your reading goal, and what to read next.")

# opens by itself for new users (when the reading list is still empty)
with st.expander("ℹ️ How it works", expanded=len(reading_list) == 0):
    st.markdown("""
1. **Set up your reading time** in the sidebar: how many minutes a day you can read, how fast you read,
   a goal (like 4 books by a certain date), and the genres you like.
2. **🔍 Find Books:** search millions of books from [Open Library](https://openlibrary.org) and add them to
   your reading list.
3. **📅 My Plan:** see the start and finish date for every book on your list, and whether you're on track for your
   goal. If you're behind, it tells you how many minutes a day you'd need.
4. **📖 Reading Log:** write down how many minutes you read each day. Read at least 10 minutes a day to keep your
   streak going.
5. **⏳ I Have X Days:** going on a trip or have a break coming up? Find well-reviewed books short enough to finish
   in that time.
6. **💡 For You:** get recommendations in the genres you like.
7. **📧 Weekly Email:** get this week's plan sent to your inbox.
""")
    if on_website():
        st.markdown("**Note:** on this website, your reading list, settings, and log are only kept while this tab "
                    "is open (so nobody else can see them). To save them for next time, run the app on your own "
                    "computer (see our [GitHub repo](https://github.com/erikolmen/reading-list-planner)).")
    else:
        st.markdown("Your reading list, settings, and reading log are saved, so they'll still be here next time "
                    "you open the app.")

find_tab, plan_tab, log_tab, days_tab, recs_tab, email_tab = st.tabs(
    ["🔍 Find Books", "📅 My Plan", "📖 Reading Log", "⏳ I Have X Days", "💡 For You", "📧 Weekly Email"])

#
# FIND BOOKS
#

with find_tab:
    with st.form("search_form"):
        query = st.text_input("Search by title or author", placeholder='e.g. "project hail mary" or "tolkien"')
        searched = st.form_submit_button("Search", type="primary")

    if searched:
        try:
            st.session_state["search_results"] = search_books(query)
            st.session_state["search_error"] = None
        except (ValueError, BookSearchError) as err:
            st.session_state["search_results"] = []
            st.session_state["search_error"] = str(err)
        st.session_state["last_query"] = query.strip()

    if st.session_state.get("search_error"):
        st.warning(st.session_state["search_error"])
    elif "search_results" in st.session_state and len(st.session_state["search_results"]) == 0:
        st.warning(f"No books found for \"{st.session_state['last_query']}\". Try a different title or author.")

    for book in st.session_state.get("search_results", []):
        show_book_card(book, button_key=f"add_search_{book['key']}")

#
# MY PLAN
#

with plan_tab:
    if len(reading_list) == 0:
        st.info("Your reading list is empty. Add some books in the 🔍 Find Books tab!")
    else:
        schedule = plan_schedule(reading_list, minutes_per_day, minutes_per_page, today)

        show_goal_check()

        # SUMMARY NUMBERS
        total_hours = 0
        for row in schedule:
            total_hours += row["hours_to_read"]
        books_column, hours_column, finish_column = st.columns(3)
        books_column.metric("Books on your list", len(reading_list))
        hours_column.metric("Hours of reading", round(total_hours, 1))
        finish_column.metric("You'll finish everything on", nice_date(schedule[-1]["finish"]))

        # SCHEDULE TABLE (with a remove button for each book)
        st.subheader("Reading Schedule")
        column_sizes = [4, 1, 1, 1, 2, 2, 1]
        header = st.columns(column_sizes)
        for column, label in zip(header, ["Book", "Pages", "Hours", "Days", "Start", "Finish", ""]):
            column.markdown(f"**{label}**")

        for book, row in zip(reading_list, schedule):
            columns = st.columns(column_sizes)
            columns[0].markdown(f"**{row['title']}**  \n{row['author']}")
            if book["pages_estimated"]:
                columns[1].markdown(f"{row['pages']}*")
            else:
                columns[1].markdown(str(row["pages"]))
            columns[2].markdown(str(row["hours_to_read"]))
            columns[3].markdown(str(row["days"]))
            columns[4].markdown(nice_date(row["start"]))
            columns[5].markdown(nice_date(row["finish"]))
            columns[6].button("✕", key=f"remove_{row['key']}", help="Remove from list",
                              on_click=remove_from_list, args=(book,))

        for book in reading_list:
            if book["pages_estimated"]:
                st.caption("\\* Open Library doesn't have a page count for this book, so we estimated 300 pages.")
                break

        # TIMELINE CHART
        # px.timeline bars stop at the start of the end date, so adding 1 day so the last day shows up
        end_dates = []
        for row in schedule:
            end_dates.append(row["finish"] + timedelta(days=1))
        chart_data = pd.DataFrame(schedule)
        chart_data["end"] = end_dates
        fig = px.timeline(chart_data, x_start="start", x_end="end", y="title", labels={"title": "Book"},
                          title=f"Reading Timeline ({minutes_per_day} minutes a day)")
        fig.update_yaxes(autorange="reversed")  # so the first book is at the top
        st.plotly_chart(fig)

#
# READING LOG
#

with log_tab:
    st.markdown(f"Keep track of how many minutes you read each day. Any day with at least **{STREAK_MINIMUM} "
                "minutes** counts toward your streak (and today doesn't break it until it's over).")

    with st.form("log_form"):
        date_column, minutes_column = st.columns(2)
        date_column.date_input("Date", value=today, max_value=today, key="log_date",
                               help="Logging the same date again replaces the minutes you entered before.")
        minutes_column.number_input("Minutes read", min_value=0, max_value=600, value=minutes_per_day, step=5,
                                    key="log_minutes")
        st.form_submit_button("Log reading", type="primary", on_click=save_reading)

    if st.session_state.get("log_error"):
        st.error(st.session_state.pop("log_error"))

    streaks = streak_stats(log, today=today)
    summary = log_summary(log, minutes_per_day)

    current_column, longest_column, minutes_column, goal_column = st.columns(4)
    current_column.metric("Current streak", days_text(streaks["current"]) + " 🔥")
    longest_column.metric("Longest streak", days_text(streaks["longest"]))
    minutes_column.metric("Minutes logged", summary["total_minutes"])
    goal_column.metric("Days you hit your goal", f"{summary['goal_days']} of {summary['days_logged']}")

    if len(log) == 0:
        st.info("No reading logged yet. Log today's reading above to start your streak!")
    else:
        # THE LOG ITSELF (every day logged, newest first)
        st.subheader("📋 Your Log")
        table_rows = []
        for entry in log_entries(log, minutes_per_day):
            table_rows.append({
                "Date": nice_date(entry["date"]),
                "Minutes read": entry["minutes"],
                "Hit daily goal": "✅" if entry["hit_goal"] else "",
                "Counts for streak": "✅" if entry["counts_for_streak"] else "",
            })
        st.dataframe(pd.DataFrame(table_rows), hide_index=True)

        # READING LOG CHART (last 30 days, including days with nothing logged)
        chart_rows = []
        for days_ago in range(29, -1, -1):
            day = today - timedelta(days=days_ago)
            minutes = log.get(day, 0)
            if minutes >= minutes_per_day:
                status = "hit daily goal"
            elif minutes >= STREAK_MINIMUM:
                status = "counts for streak"
            else:
                status = "missed"
            chart_rows.append({"date": day, "minutes": minutes, "status": status})

        colors = {"hit daily goal": "#1f77b4", "counts for streak": "#9ecae1", "missed": "lightgray"}
        fig = px.bar(pd.DataFrame(chart_rows), x="date", y="minutes", color="status", color_discrete_map=colors,
                     title="Last 30 Days",
                     labels={"date": "Day", "minutes": "Minutes Read", "status": ""})
        fig.add_hline(y=minutes_per_day, line_dash="dash", annotation_text="daily goal")
        st.plotly_chart(fig)

#
# I HAVE X DAYS
#

with days_tab:
    st.markdown("Got a break coming up? Tell us how much time you have, and we'll find well-reviewed books "
                "you can actually finish.")

    with st.form("days_form"):
        days_column, minutes_column, genre_column = st.columns(3)
        days = days_column.number_input("How many days?", min_value=1, max_value=60, value=7, step=1)
        break_minutes = minutes_column.number_input("Minutes per day", min_value=5, max_value=600,
                                                    value=minutes_per_day, step=5)
        genre_options = ["Any genre"] + list(GENRES.keys())
        default_genre = 0
        if len(st.session_state["favorite_genres"]) > 0:
            default_genre = genre_options.index(st.session_state["favorite_genres"][0])  # their first favorite
        genre_choice = genre_column.selectbox("Genre", genre_options, index=default_genre)
        find_clicked = st.form_submit_button("Find books", type="primary")

    if find_clicked:
        genre = None
        genre_text = ""
        if genre_choice != "Any genre":
            genre = genre_choice
            genre_text = genre + " "
        try:
            with st.spinner("Looking for books..."):
                st.session_state["days_results"] = books_i_can_finish(days, break_minutes, minutes_per_page,
                                                                      genre=genre, reading_list=reading_list)
            st.session_state["days_message"] = (f"{days} days × {break_minutes} minutes a day = up to "
                                                f"**{max_pages(days, break_minutes, minutes_per_page)} pages**. "
                                                f"Top rated {genre_text}books you can finish:")
            st.session_state["days_error"] = None
        except BookSearchError as err:
            st.session_state["days_results"] = []
            st.session_state["days_error"] = str(err)

    if st.session_state.get("days_error"):
        st.warning(st.session_state["days_error"])
    elif "days_results" in st.session_state:
        if len(st.session_state["days_results"]) == 0:
            st.warning("We couldn't find any books short enough. Try more days or more minutes per day.")
        else:
            st.markdown(st.session_state["days_message"])
            for book in st.session_state["days_results"]:
                show_book_card(book, button_key=f"add_days_{book['key']}")

#
# FOR YOU (RECOMMENDATIONS)
#

with recs_tab:
    genres = favorite_genres_first(reading_list, st.session_state["favorite_genres"])
    if len(genres) == 0:
        st.info("Pick some genres you like in the sidebar (or add a few books to your reading list), "
                "and we'll recommend books in those genres.")
    else:
        st.markdown("Recommendations based on the genres you like and the books on your list: **"
                    + ", ".join(genres[0:5]) + "**")

        if st.button("Get recommendations", type="primary"):
            try:
                with st.spinner("Finding top rated books in your genres (this takes a few seconds)..."):
                    st.session_state["recs"] = recommend(reading_list, st.session_state["favorite_genres"])
                st.session_state["recs_error"] = None
            except BookSearchError as err:
                st.session_state["recs_error"] = str(err)

        if st.session_state.get("recs_error"):
            st.warning(st.session_state["recs_error"])
        for book in st.session_state.get("recs", []):
            show_book_card(book, button_key=f"add_rec_{book['key']}", reason=book["because_you_like"])

#
# WEEKLY EMAIL
#

with email_tab:
    st.markdown("Get your plan for the week in your inbox: the books to read this week, your daily target, "
                "your streak, and a book we think you'll like.")

    st.text_input("Your email address", placeholder="you@example.com", key="email_to")
    preview_column, send_column, _ = st.columns([1, 1, 2])
    preview_clicked = preview_column.button("👀 Preview email")
    if on_website():
        # anyone can use the website, so sending is turned off (nobody can send emails from our gmail account)
        send_clicked = False
        st.info("You can preview the email here, but sending is turned off on the website. To get it in your inbox, "
                "run the app on your own computer with your Gmail set up (see our README).")
    else:
        send_clicked = send_column.button("📧 Send email", type="primary")

    if preview_clicked or send_clicked:
        st.session_state["show_email"] = True

    if send_clicked:
        subject, html = weekly_email()
        try:
            send_email(st.session_state["email_to"], subject, html)
            st.success(f"Sent! Check {st.session_state['email_to'].strip()} for your reading plan.")
        except (ValueError, EmailError) as err:
            st.error(str(err))

    if st.session_state.get("show_email"):
        subject, html = weekly_email()
        st.markdown(f"**Subject:** {subject}")
        with st.container(border=True):
            st.html(html)
