# this is the "app/books.py" file...

# searching for books with the Open Library API
# docs: https://openlibrary.org/dev/docs/api/search

# 1. IMPORTS AT THE TOP

import json
import time

import requests

# 2. FOLLOWED BY ANY CONSTANTS

SEARCH_URL = "https://openlibrary.org/search.json"

# open library asks apps to say who they are in the User-Agent header
HEADERS = {"User-Agent": "ReadingListPlanner/1.0 (student class project)"}

# only asking for the fields we need, otherwise the response is really big
FIELDS = "key,title,author_name,first_publish_year,number_of_pages_median,subject,ratings_average,ratings_count,cover_i"

DEFAULT_PAGES = 300  # used when open library doesn't have a page count


class BookSearchError(Exception):
    """Raised when we can't get book data from Open Library (after retrying)."""


# 3. FUNCTIONS


def get_json(params, retries=3):
    """
    Sends a request to the Open Library search API and returns the parsed response.
    Tries up to 3 times, since open library sometimes drops the connection.

    Params: params (dict) the search parameters, like {"q": "the hobbit", "limit": 5}

    Returns: (dict) the parsed response, like {"numFound": 1, "docs": [...]}
    """
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(SEARCH_URL, params=params, headers=HEADERS, timeout=15)
            response.raise_for_status()  # turns error status codes (like 503) into exceptions
            return json.loads(response.text)
        except (requests.exceptions.RequestException, ValueError) as err:
            if attempt == retries:
                raise BookSearchError("Couldn't reach Open Library. Please try again in a minute.") from err
            time.sleep(attempt)  # wait a little longer after each failed try


def parse_book(doc):
    """
    Cleans up one search result into the book info we use in the app.

    Params: doc (dict) one item from the "docs" list in the API response

    Returns: (dict) like {"key": "/works/OL...", "title": "Project Hail Mary", "pages": 496, ...}
    """
    # some books are missing fields, so using .get() with a default instead of doc["..."]
    authors = doc.get("author_name", ["Unknown"])
    pages = doc.get("number_of_pages_median")
    rating = doc.get("ratings_average")

    return {
        "key": doc["key"],
        "title": doc["title"],
        "author": ", ".join(authors[0:2]),  # only showing the first 2 authors
        "year": doc.get("first_publish_year"),
        "pages": pages or DEFAULT_PAGES,
        "pages_estimated": pages is None,  # so we can tell the user it's a guess
        "rating": round(rating, 2) if rating else None,
        "num_ratings": doc.get("ratings_count", 0),
        "cover_id": doc.get("cover_i"),
        "subjects": doc.get("subject", []),
    }


def search_books(query, limit=10, sort=None):
    """
    Searches Open Library for books.

    Params:
        query (str) like "project hail mary" (or a fancier query like 'subject:"fantasy"')
        limit (int) the max number of results
        sort (str) optional, like "rating" to get the highest rated books first

    Returns: (list of dict) one dict per book (an empty list if nothing matched)
    """
    query = query.strip()
    if not query:
        raise ValueError("Please enter a title or author to search for.")

    params = {"q": query, "limit": limit, "fields": FIELDS}
    if sort:
        params["sort"] = sort

    parsed_response = get_json(params)

    books = []
    for doc in parsed_response["docs"]:
        books.append(parse_book(doc))
    return books


def book_details(book):
    """
    Params: book (dict) a book from search_books()

    Returns: (str) a short line about the book, like "Andy Weir · 2021 · 496 pages · ★ 4.54 (203 ratings)"
    """
    details = [book["author"]]
    if book["year"]:
        details.append(str(book["year"]))
    if book["pages_estimated"]:
        details.append("page count unknown")
    else:
        details.append(f"{book['pages']} pages")
    if book["rating"]:
        details.append(f"★ {book['rating']} ({book['num_ratings']} ratings)")
    return " · ".join(details)


def cover_url(cover_id):
    """
    Params: cover_id (int) the "cover_id" of a book, or None

    Returns: (str) the url of the book's cover image, or None if it doesn't have one
    """
    if not cover_id:
        return None
    return f"https://covers.openlibrary.org/b/id/{int(cover_id)}-M.jpg"


# 4. MAIN CONDITIONAL

if __name__ == "__main__":

    query = input("Please input a book title or author (e.g. 'project hail mary'): ") or "project hail mary"

    for book in search_books(query, limit=5):
        print(f"{book['title']} by {book['author']} ({book['year']}) - {book['pages']} pages, rating: {book['rating']}")
