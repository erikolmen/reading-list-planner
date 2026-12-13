# Reading List Planner

A web app that turns "I want to read more" into an actual plan. Add books, say how many minutes a day you can read, and see when you'll finish each one. It also tracks your reading streak, finds books you can finish in the time you have, recommends books in the genres you like, and emails you a weekly plan.

Built with Python, Streamlit, and the [Open Library API](https://openlibrary.org/developers/api).

**Try it out: https://reading-list-planner.streamlit.app/** (see [Deployment](#deployment) for how the website version works)
(It's on Streamlit's free plan, so it may be asleep. If it is, click "Yes, get this app back up!" and it will load in about a minute.)

See our [requirements document](docs/requirements.pdf) for the full plan (user stories, requirements, and wireframes), and our [Colab notebook](https://colab.research.google.com/drive/16DeV2NPdGvzoVvRiQAqoYSXcromjyVTG) for how we explored the API first.

## Features

The web app has these tabs (plus a sidebar with your settings):

| Tab | Description |
| --- | --- |
| Sidebar | Set how many minutes a day you can read, your reading speed (minutes per page), a goal (like 4 books by a certain date), and the genres you like |
| 🔍 Find Books | Search Open Library by title or author, and add books to your reading list |
| 📅 My Plan | Your reading schedule (start and finish dates for each book), a timeline chart, and whether you're on track for your goal (and how many minutes a day you'd need if you're not) |
| 📖 Reading Log | Log the minutes you read each day, see every day you've logged in a table, your current and longest streak, and a chart of the last 30 days |
| ⏳ I Have X Days | Enter how many days you have (like a week of break) and get top rated books short enough to finish, optionally in a genre |
| 💡 For You | Recommendations of top rated books in the genres you picked in the sidebar and the genres on your reading list |
| 📧 Weekly Email | Preview and send an email with this week's books, your daily target, your streak, and a recommended book |

Your reading list, settings, and reading log are saved in the "data" folder, so they're still there next time you open the app.

## Prerequisites

Install python version 3.x (for example using Anaconda).

## Setup

1. Clone [the repo](https://github.com/erikolmen/reading-list-planner) from GitHub, and put it somewhere (like your Desktop).
2. Navigate to the local repo from the command line (for example if on your desktop):

```sh
cd ~/Desktop/reading-list-planner
```

3. Create a new Anaconda virtual environment called "reading-env" (first time only):

```sh
conda create -n reading-env python=3.11
```

4. Activate the virtual environment as necessary (every time you come back to the project):

```sh
conda activate reading-env
```

5. Install package dependencies:

```sh
pip install -r requirements.txt
```

### Secret Credentials

The book search doesn't need an API key (Open Library is free and open).

The weekly email is sent from a Gmail account, using an "app password" (not your normal Gmail password). To get one, turn on 2-Step Verification for the Gmail account, then create an app password at https://myaccount.google.com/apppasswords. Then create a local ".env" file in the root directory of the repo and place inside contents like the following:

```sh
# this is the ".env" file...

# the gmail account the weekly email gets sent from:
GMAIL_ADDRESS="your.address@gmail.com"

# the 16 letter app password from google, without the spaces (not your normal password):
GMAIL_APP_PASSWORD="abcdefghijklmnop"
```

The ".env" file is listed in the ".gitignore" file, so your credentials will NOT be uploaded to GitHub. The "data" folder is also in the ".gitignore", so your reading list and reading log stay on your computer.

Everything else in the app works without a ".env" file. If it's missing, the Weekly Email tab just shows a message saying email isn't set up yet.

## Usage

Run the web app (then visit http://localhost:8501 in a browser, if it doesn't open by itself):

```sh
streamlit run streamlit_app.py
```

Search for books from the command line:

```sh
python -m app.books
```

Build this week's email from your saved data, and optionally send it, from the command line:

```sh
python -m app.email_service
```

## Deployment

Our app is live at https://reading-list-planner.streamlit.app/. We deploy it for free on [Streamlit Community Cloud](https://streamlit.io/cloud):

1. Sign in to Streamlit Community Cloud with GitHub, and click "Create app".
2. Choose this repo, the `main` branch, and `streamlit_app.py` as the main file.
3. Under "Advanced settings", paste this into the "Secrets" box (Streamlit makes it available as an environment variable):

```toml
WEBSITE_MODE = "true"
```

Each push to the `main` branch updates the deployed app.

`WEBSITE_MODE` makes the public website safe for anyone to use:

  + **Each visitor's data stays in their own browser tab.** The website doesn't save anything to files, so visitors don't share (or see) each other's reading list, settings, or log. The tradeoff is that the data goes away when the tab is closed. To keep it for next time, run the app on your own computer (see "Setup" above).
  + **Sending email is turned off.** Anyone can use the website, so we don't put our Gmail credentials on it (that would let strangers send emails from our account). Visitors can still preview the weekly email.

For real use by lots of people, we'd need user accounts and a database (see "Out of Scope" in our requirements document).

## Testing

To run tests:

```sh
pytest
```

The tests don't use the internet, or touch your real data:

  + Instead of calling the live Open Library API, they use real API responses we saved in the "test/mock_data" folder (see the `fake_api` fixture in "conftest.py").
  + Instead of sending real emails, they use a fake Gmail server (the `fake_gmail` fixture).
  + Instead of saving to the "data" folder, they save to a temporary folder (the `data_folder` fixture).

The tests in "test/streamlit_app_test.py" test the web app itself, using Streamlit's [built-in testing tool](https://docs.streamlit.io/develop/api-reference/app-testing) to click buttons and fill out forms.

## Continuous Integration

[![Python application](https://github.com/erikolmen/reading-list-planner/actions/workflows/python-app.yml/badge.svg)](https://github.com/erikolmen/reading-list-planner/actions/workflows/python-app.yml)

This repo uses GitHub Actions as an automatic check step. Whenever code is pushed to, or a pull request is opened against, the `main` branch, GitHub will:

1. Download the code and set up Python.
2. Install the packages listed in `requirements.txt`.
3. Run `flake8` to check for Python syntax errors.
4. Run `pytest` to run all of the automated tests.

Since our tests use saved API responses and a fake Gmail server, the workflow doesn't need any repository secrets.

If any of these steps fail, the pull request shows a red X, and the code should be fixed before merging. If they all pass, it shows a green check. See `.github/workflows/python-app.yml` for the workflow configuration.

## AI Credit

We used Claude Code to help review the code, especially the Streamlit interface, the Open Library search queries for the recommendations and the "I have X days" finder, the Gmail email, and the tests (like the fake API and fake Gmail fixtures). After trying to design the site ourselves, we realized that Claude would do a better job with the visual aspects, so we had it change the design. We also used it to troubleshoot problems and check that our tests and CI build pass. Before building the app, we tried out the Open Library API ourselves in our Colab notebook, to see what data it has and what problems we'd need to handle (like books with no page count).
