# this is the "app/books.py" file...

# searching for books with the Open Library API
# docs: https://openlibrary.org/dev/docs/api/search

# 1. IMPORTS AT THE TOP

import json
import time
from operator import itemgetter

import requests

# 2. FOLLOWED BY ANY CONSTANTS

SEARCH_URL = "https://openlibrary.org/search.json"

# open library asks apps to say who they are in the User-Agent header
HEADERS = {"User-Agent": "ReadingListPlanner/1.0 (student class project)"}

# only asking for the fields we need, otherwise the response is really big
FIELDS = "key,title,author_name,first_publish_year,number_of_pages_median,subject,ratings_average,ratings_count,cover_i"

DEFAULT_PAGES = 300  # used when open library doesn't have a page count

# when we sorted by rating with no minimum, the top results were random books with a single 5 star rating
MIN_RATINGS = 100

# "keywords" are what to look for in a book's subjects
# "search" is the subject to use when searching for more books in that genre
GENRES = {
    "Science Fiction": {"keywords": ["science fiction", "science-fiction", "sci-fi"], "search": "science fiction"},
    "Fantasy": {"keywords": ["fantasy"], "search": "fantasy"},
    "Memoir & Biography": {"keywords": ["memoir", "autobiography", "biography"], "search": "autobiography"},
    "Self-Help": {"keywords": ["self-help", "personal growth", "self-actualization", "habit"], "search": "self-help"},
    "Mystery & Thriller": {"keywords": ["mystery", "detective", "thriller", "suspense"], "search": "mystery"},
    "Romance": {"keywords": ["romance", "love stories"], "search": "romance"},
    "History": {"keywords": ["history"], "search": "history"},
    "Business": {"keywords": ["business", "economics", "management"], "search": "business"},
}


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


def book_genres(subjects, min_matches=2):
    """
    Figures out which of our GENRES a book is in, based on its subjects.

    Params:
        subjects (list of str) the book's subjects
        min_matches (int) how many of the subjects need to match for the genre to count
            (we use 2, because with only 1 the stray tags get through, like The Hobbit counting as sci-fi)

    Returns: (list of str) the book's genres, like ["Fantasy"]
    """
    genres = []
    for genre in GENRES:
        matches = 0
        for subject in subjects:
            for keyword in GENRES[genre]["keywords"]:
                if keyword in subject.lower():
                    matches += 1
                    break  # only counting each subject once
        if matches >= min_matches:
            genres.append(genre)
    return genres


def taste_profile(reading_list):
    """
    Counts how many books in the reading list are in each genre.

    Returns: (list of tuples) like [("Fantasy", 2), ("Science Fiction", 1)], most common first
    """
    genre_counts = {}
    for book in reading_list:
        for genre in book_genres(book["subjects"]):
            if genre in genre_counts:
                genre_counts[genre] += 1
            else:
                genre_counts[genre] = 1

    return sorted(genre_counts.items(), key=itemgetter(1), reverse=True)


def is_on_list(book, reading_list):
    # checking the title too, since open library sometimes has more than one "work" for the same book
    for list_book in reading_list:
        if book["key"] == list_book["key"] or book["title"].lower() == list_book["title"].lower():
            return True
    return False


def favorite_genres_first(reading_list, favorite_genres=None):
    """
    Combines the genres the user picked with the genres of the books on their list.

    Params:
        reading_list (list of dict) the user's books
        favorite_genres (list of str) optional, the genres they picked in the sidebar, like ["Fantasy"]

    Returns: (list of str) the genres they picked first, then the most common genres on their list
    """
    genres = []
    for genre in favorite_genres or []:
        genres.append(genre)
    for genre, count in taste_profile(reading_list):
        if genre not in genres:
            genres.append(genre)
    return genres


def recommend(reading_list, favorite_genres=None, top_genres=5, per_genre=2):
    """
    Finds highly rated books in the user's top genres that aren't already on their list.

    Params:
        reading_list (list of dict) the user's books
        favorite_genres (list of str) optional, the genres they picked in the sidebar (these go first)
        top_genres (int) how many genres to use
        per_genre (int) how many books to recommend for each genre

    Returns: (list of dict) the recommended books, each with a "because_you_like" genre
    """
    recs = []
    genres = favorite_genres_first(reading_list, favorite_genres)[0:top_genres]

    for genre in genres:
        if len(recs) > 0:
            time.sleep(1)  # waiting a second between requests so we don't overload the free API

        query = f'subject:"{GENRES[genre]["search"]}" ratings_count:[{MIN_RATINGS} TO *]'
        results = search_books(query, limit=per_genre + 6, sort="rating")  # getting extras in case some get skipped

        added = 0
        for book in results:
            if added == per_genre:
                break
            if is_on_list(book, reading_list) or is_on_list(book, recs):
                continue
            book["because_you_like"] = genre
            recs.append(book)
            added += 1

    return recs


def max_pages(days, minutes_per_day, minutes_per_page):
    """
    Returns: (int) the most pages someone can read in that many days, like 280
    """
    if days < 1 or minutes_per_day < 1 or minutes_per_page <= 0:
        raise ValueError("Days, minutes per day, and minutes per page need to be more than zero.")
    return int(days * minutes_per_day / minutes_per_page)


def books_i_can_finish(days, minutes_per_day, minutes_per_page, genre=None, reading_list=None, limit=5):
    """
    Finds highly rated books that are short enough to finish in a certain number of days.

    Params:
        days (int) how many days the user has, like 7
        minutes_per_day (int) how long they can read each day, like 60
        minutes_per_page (float) their reading speed, like 1.5
        genre (str) optional, one of the GENRES like "Fantasy"
        reading_list (list of dict) optional, books to leave out (since they're already on the list)
        limit (int) how many books to return

    Returns: (list of dict) books short enough to finish in time, highest rated first
    """
    page_limit = max_pages(days, minutes_per_day, minutes_per_page)
    if page_limit < 50:
        return []  # nothing that short is a real book (we skip short stories and pamphlets)

    # the search lets you filter with ranges like [50 TO 280], for page counts and number of ratings
    query = f"ratings_count:[{MIN_RATINGS} TO *] number_of_pages_median:[50 TO {page_limit}]"
    if genre:
        query = f'subject:"{GENRES[genre]["search"]}" ' + query

    results = search_books(query, limit=limit + 5, sort="rating")

    books = []
    for book in results:
        if len(books) == limit:
            break
        if reading_list and is_on_list(book, reading_list):
            continue
        books.append(book)
    return books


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
