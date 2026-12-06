"""
Assignment 1 - Task 1: API Data Retrieval and Storage

Fetches book records from the public Crossref Works REST API,
extracts title, author, and publication year, stores them in a local
SQLite database, and displays the stored records in the terminal.
"""

from pathlib import Path
import sqlite3
import sys
from typing import Any

import requests

# Public REST API endpoint (no API key required)
API_URL = "https://api.crossref.org/works"
DEFAULT_QUERY = "artificial intelligence"
DEFAULT_LIMIT = 10
REQUEST_TIMEOUT = 20

# Resolve database path relative to this script so it works from any working directory
DB_PATH = Path(__file__).resolve().parent / "database" / "books.db"


def _extract_title(raw_book: dict[str, Any]) -> str:
    """Extract a clean title string from a Crossref book item."""
    raw_title = raw_book.get("title")
    if isinstance(raw_title, list):
        titles = [t.strip() for t in raw_title if isinstance(t, str) and t.strip()]
        return titles[0] if titles else "Unknown Title"
    if isinstance(raw_title, str) and raw_title.strip():
        return raw_title.strip()
    return "Unknown Title"


def _extract_authors(raw_book: dict[str, Any]) -> str:
    """Extract a comma-separated author string from Crossref author objects."""
    raw_authors = raw_book.get("author")
    if not isinstance(raw_authors, list):
        return "Unknown Author"

    formatted_authors: list[str] = []
    for entry in raw_authors:
        if not isinstance(entry, dict):
            continue
        given = entry.get("given")
        family = entry.get("family")
        org_name = entry.get("name")

        if isinstance(given, str) and isinstance(family, str):
            full_name = f"{given.strip()} {family.strip()}".strip()
        elif isinstance(family, str) and family.strip():
            full_name = family.strip()
        elif isinstance(org_name, str) and org_name.strip():
            full_name = org_name.strip()
        else:
            full_name = ""

        if full_name:
            formatted_authors.append(full_name)

    return ", ".join(formatted_authors) if formatted_authors else "Unknown Author"


def _extract_publication_year(raw_book: dict[str, Any]) -> int | None:
    """Extract the integer publication year from Crossref date-parts metadata."""
    published = raw_book.get("published")
    if not isinstance(published, dict):
        return None

    date_parts = published.get("date-parts")
    if not isinstance(date_parts, list) or not date_parts:
        return None

    first_part = date_parts[0]
    if not isinstance(first_part, list) or not first_part:
        return None

    year = first_part[0]
    if isinstance(year, int) and not isinstance(year, bool):
        return year
    if isinstance(year, str) and year.strip().isdigit():
        return int(year.strip())
    return None


def parse_book_record(raw_book: Any) -> dict[str, Any] | None:
    """Extract and normalize title, author, and publication year from a raw API item."""
    if not isinstance(raw_book, dict):
        return None

    title = _extract_title(raw_book)
    author = _extract_authors(raw_book)
    publication_year = _extract_publication_year(raw_book)

    # Skip completely empty records where every field had to fall back
    if title == "Unknown Title" and author == "Unknown Author" and publication_year is None:
        return None

    return {
        "title": title,
        "author": author,
        "publication_year": publication_year,
    }


def fetch_books_from_api(
    query: str = DEFAULT_QUERY,
    limit: int = DEFAULT_LIMIT,
    api_url: str = API_URL,
    timeout: int = REQUEST_TIMEOUT,
) -> list[dict[str, Any]]:
    """Fetch book records from the public REST API and handle network or format errors."""
    params = {
        "filter": "type:monograph",
        "query": query,
        "rows": limit,
        "select": "title,author,published",
    }
    headers = {
        "User-Agent": "AccuKnox-AI-Security-Assignment/1.0",
    }

    try:
        response = requests.get(api_url, params=params, headers=headers, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError(f"API request timed out after {timeout} seconds.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError("Network error: could not connect to the book API.") from exc
    except requests.exceptions.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else "unknown"
        raise RuntimeError(f"API returned HTTP error status {status_code}.") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(f"Unexpected API request failure: {exc}") from exc
    except ValueError as exc:
        raise RuntimeError("API returned invalid JSON data.") from exc

    message = payload.get("message") if isinstance(payload, dict) else None
    items = message.get("items") if isinstance(message, dict) else None
    if not isinstance(items, list):
        raise RuntimeError("Unexpected API response format: missing 'message.items' list.")

    books: list[dict[str, Any]] = []
    for item in items:
        parsed = parse_book_record(item)
        if parsed is not None:
            books.append(parsed)

    return books


def init_database(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Create the SQLite database directory, file, and books table if they do not exist."""
    # Automatically create parent folder (Assignment_1_Python/database/) if missing
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create the main books table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            publication_year INTEGER
        )
        """
    )

    # Prevent duplicate rows across repeated runs, even when publication_year is NULL
    cursor.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_books_unique
        ON books (title, author, COALESCE(publication_year, -1))
        """
    )

    conn.commit()
    return conn


def insert_books(conn: sqlite3.Connection, books: list[dict[str, Any]]) -> int:
    """Insert book records into SQLite using parameterized queries and return inserted count."""
    if not books:
        return 0

    rows = [
        (book["title"], book["author"], book["publication_year"])
        for book in books
    ]

    before_changes = conn.total_changes
    cursor = conn.cursor()
    # Parameterized placeholders (?) prevent SQL injection and safely handle special characters
    cursor.executemany(
        """
        INSERT OR IGNORE INTO books (title, author, publication_year)
        VALUES (?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return conn.total_changes - before_changes


def fetch_stored_books(conn: sqlite3.Connection) -> list[tuple[int, str, str, int | None]]:
    """Retrieve all stored book records from the SQLite database."""
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, title, author, publication_year
        FROM books
        ORDER BY id ASC
        """
    )
    return cursor.fetchall()


def truncate_text(text: str, max_length: int) -> str:
    """Shorten text with '...' if it exceeds the column width."""
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."


def display_books(books: list[tuple[int, str, str, int | None]]) -> None:
    """Print retrieved book records in a clean, readable terminal table."""
    if not books:
        print("No books found in the database.")
        return

    # Column widths chosen for clean terminal output
    id_w, title_w, author_w, year_w = 4, 42, 30, 6
    separator = f"+-{'-' * id_w}-+-{'-' * title_w}-+-{'-' * author_w}-+-{'-' * year_w}-+"

    print(separator)
    print(f"| {'ID':<{id_w}} | {'Title':<{title_w}} | {'Author':<{author_w}} | {'Year':<{year_w}} |")
    print(separator)

    for book_id, title, author, year in books:
        title_display = truncate_text(title, title_w)
        author_display = truncate_text(author, author_w)
        year_display = str(year) if year is not None else "N/A"
        print(
            f"| {book_id:<{id_w}} | {title_display:<{title_w}} | "
            f"{author_display:<{author_w}} | {year_display:<{year_w}} |"
        )

    print(separator)
    print(f"Total books stored: {len(books)}")


def main() -> int:
    """Orchestrate API retrieval, SQLite storage, and terminal display."""
    # Ensure non-ASCII titles/authors display cleanly on Windows terminals
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print(f"Fetching books from Crossref API (query='{DEFAULT_QUERY}', limit={DEFAULT_LIMIT})...")
    api_failed = False
    fetched_books: list[dict[str, Any]] = []

    try:
        fetched_books = fetch_books_from_api()
        print(f"Retrieved {len(fetched_books)} book record(s) from the API.")
    except RuntimeError as exc:
        api_failed = True
        print(f"Warning: {exc}")

    conn: sqlite3.Connection | None = None
    try:
        conn = init_database(DB_PATH)
        print(f"Connected to SQLite database: {DB_PATH}")

        if fetched_books:
            inserted_count = insert_books(conn, fetched_books)
            print(f"Inserted {inserted_count} new record(s) into SQLite.")

        stored_books = fetch_stored_books(conn)
        print("\nStored Books in Database:")
        display_books(stored_books)
    except sqlite3.Error as exc:
        print(f"Database error: {exc}", file=sys.stderr)
        return 1
    finally:
        if conn is not None:
            conn.close()

    return 1 if api_failed and not fetched_books else 0


if __name__ == "__main__":
    raise SystemExit(main())
