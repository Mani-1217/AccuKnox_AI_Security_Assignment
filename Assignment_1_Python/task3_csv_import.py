"""
Assignment 1 - Task 3: CSV Data Import to Database

Reads user records (name, email) from a CSV file, validates required fields
and email format, inserts valid unique records into a local SQLite database
using parameterized queries, and displays inserted records plus a summary of
successful and rejected rows.
"""

import argparse
import csv
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any

# Default file paths resolved relative to this script
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CSV_PATH = BASE_DIR / "data" / "users.csv"
DEFAULT_DB_PATH = BASE_DIR / "database" / "users.db"

REQUIRED_COLUMNS = ("name", "email")

# Reasonable email validation pattern (local@domain.tld)
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def is_valid_email(email: str) -> bool:
    """Validate basic email structure and reject common malformed patterns."""
    if not email or len(email) > 254:
        return False
    if ".." in email or not EMAIL_PATTERN.fullmatch(email):
        return False

    local_part, domain = email.rsplit("@", 1)
    if local_part.startswith(".") or local_part.endswith("."):
        return False

    # Each domain label must not start or end with a hyphen
    domain_labels = domain.split(".")
    if any(not label or label.startswith("-") or label.endswith("-") for label in domain_labels):
        return False

    return True


def init_database(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Create the database directory, SQLite file, and users table if missing."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)

    # Enforce unique email addresses at the database level (case-insensitive)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    return conn


def _normalize_headers(fieldnames: list[str] | None) -> dict[str, str]:
    """Validate CSV headers and map normalized column names to actual header keys."""
    if not fieldnames:
        raise ValueError("CSV file is empty or missing a header row.")

    normalized_map: dict[str, str] = {}
    for raw_header in fieldnames:
        if raw_header is None:
            continue
        cleaned = raw_header.strip().lower()
        if cleaned and cleaned not in normalized_map:
            normalized_map[cleaned] = raw_header

    missing = [col for col in REQUIRED_COLUMNS if col not in normalized_map]
    if missing:
        raise ValueError(f"Missing required CSV column(s): {', '.join(missing)}")

    return normalized_map


def validate_csv_row(
    row: dict[str | None, Any],
    header_map: dict[str, str],
) -> tuple[dict[str, str] | None, str | None]:
    """Validate one CSV row and return (cleaned_user, rejection_reason)."""
    # csv.DictReader stores unexpected extra columns under the None key
    if row.get(None):
        return None, "malformed row (extra column(s))"

    raw_name = row.get(header_map["name"])
    raw_email = row.get(header_map["email"])

    # If a row has fewer fields than the header, missing columns evaluate to None
    if raw_name is None or raw_email is None:
        return None, "malformed row (missing column value)"

    name = raw_name.strip()
    email = raw_email.strip().lower()

    if not name:
        return None, "missing name"
    if not email:
        return None, "missing email"
    if not is_valid_email(email):
        return None, f"invalid email format ({raw_email.strip()})"

    return {"name": name, "email": email}, None


def import_csv_to_database(
    csv_path: Path = DEFAULT_CSV_PATH,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Read users from CSV, validate rows, insert into SQLite, and return import stats."""
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    inserted_records: list[tuple[int, str, str]] = []
    rejected_rows: list[dict[str, Any]] = []
    total_rows = 0

    conn: sqlite3.Connection | None = None
    try:
        conn = init_database(db_path)

        with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            header_map = _normalize_headers(reader.fieldnames)

            for row_number, row in enumerate(reader, start=2):
                total_rows += 1
                cleaned_user, reason = validate_csv_row(row, header_map)
                if cleaned_user is None:
                    rejected_rows.append(
                        {
                            "row": row_number,
                            "name": (row.get(header_map["name"]) or "").strip(),
                            "email": (row.get(header_map["email"]) or "").strip(),
                            "reason": reason,
                        }
                    )
                    continue

                # Insert using parameterized SQL (?) to prevent SQL injection
                try:
                    cursor = conn.execute(
                        "INSERT INTO users (name, email) VALUES (?, ?)",
                        (cleaned_user["name"], cleaned_user["email"]),
                    )
                    inserted_records.append(
                        (cursor.lastrowid, cleaned_user["name"], cleaned_user["email"])
                    )
                except sqlite3.IntegrityError:
                    rejected_rows.append(
                        {
                            "row": row_number,
                            "name": cleaned_user["name"],
                            "email": cleaned_user["email"],
                            "reason": "duplicate email",
                        }
                    )

        conn.commit()
        stored_records = fetch_all_users(conn)
    finally:
        if conn is not None:
            conn.close()

    return {
        "total_rows": total_rows,
        "inserted_records": inserted_records,
        "rejected_rows": rejected_rows,
        "stored_records": stored_records,
    }


def fetch_all_users(conn: sqlite3.Connection) -> list[tuple[int, str, str]]:
    """Retrieve all user records currently stored in the SQLite database."""
    cursor = conn.execute("SELECT id, name, email FROM users ORDER BY id ASC")
    return cursor.fetchall()


def _truncate(text: str, width: int) -> str:
    """Shorten text to fit a terminal table column."""
    if len(text) <= width:
        return text
    return text[: width - 3] + "..."


def display_results(results: dict[str, Any], db_path: Path) -> None:
    """Print inserted records, rejection details, and overall import summary."""
    inserted = results["inserted_records"]
    rejected = results["rejected_rows"]
    stored = results["stored_records"]

    print(f"Database path: {db_path}")
    print("\nNewly Inserted Records:")
    if inserted:
        id_w, name_w, email_w = 4, 24, 34
        sep = f"+-{'-' * id_w}-+-{'-' * name_w}-+-{'-' * email_w}-+"
        print(sep)
        print(f"| {'ID':<{id_w}} | {'Name':<{name_w}} | {'Email':<{email_w}} |")
        print(sep)
        for user_id, name, email in inserted:
            print(
                f"| {user_id:<{id_w}} | {_truncate(name, name_w):<{name_w}} | "
                f"{_truncate(email, email_w):<{email_w}} |"
            )
        print(sep)
    else:
        print("  No new records were inserted during this run.")

    if rejected:
        print("\nRejected Rows:")
        for item in rejected:
            print(
                f"  - Line {item['row']}: name={item['name']!r}, "
                f"email={item['email']!r} -> {item['reason']}"
            )

    print("\nImport Summary:")
    print(f"  Total CSV rows processed : {results['total_rows']}")
    print(f"  Successfully inserted    : {len(inserted)}")
    print(f"  Rejected rows            : {len(rejected)}")
    print(f"  Total records in database: {len(stored)}")


def parse_args() -> argparse.Namespace:
    """Parse optional CLI paths for the input CSV and SQLite database."""
    parser = argparse.ArgumentParser(
        description="Validate and import user records from a CSV file into SQLite."
    )
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV_PATH, help="Path to input CSV file")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="Path to SQLite database")
    return parser.parse_args()


def main() -> int:
    """Entry point for importing CSV user records into SQLite."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args()
    print(f"Importing user records from {args.csv}...")

    try:
        results = import_csv_to_database(csv_path=args.csv, db_path=args.db)
    except (FileNotFoundError, ValueError, csv.Error, OSError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    display_results(results, args.db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
