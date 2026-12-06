"""Unit tests for Assignment 1 - Task 3 (CSV Data Import to Database)."""

from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

# Ensure Assignment_1_Python is importable regardless of test runner working directory
ASSIGNMENT_1_DIR = Path(__file__).resolve().parent.parent
if str(ASSIGNMENT_1_DIR) not in sys.path:
    sys.path.insert(0, str(ASSIGNMENT_1_DIR))

import task3_csv_import


class TestTask3CsvImport(unittest.TestCase):
    """Verify CSV parsing, validation, duplicate protection, and SQLite storage."""

    def _run_import_on_csv_text(self, csv_text: str, db_path: Path | None = None) -> dict:
        """Helper to write temporary CSV text and run import_csv_to_database."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            csv_file = tmp / "input.csv"
            csv_file.write_text(csv_text, encoding="utf-8")
            target_db = db_path if db_path is not None else (tmp / "db" / "users.db")
            return task3_csv_import.import_csv_to_database(csv_path=csv_file, db_path=target_db)

    def test_valid_records_and_parameterized_special_chars(self) -> None:
        csv_text = (
            "name,email\n"
            "Alice Johnson,alice@example.com\n"
            "\"O'Connor, Bob\",Bob.OConnor+test@sub.example.org\n"
            "\"Robert'); DROP TABLE users;--\",safe.sql@example.net\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "nested" / "users.db"
            csv_file = Path(tmpdir) / "users.csv"
            csv_file.write_text(csv_text, encoding="utf-8")

            results = task3_csv_import.import_csv_to_database(csv_path=csv_file, db_path=db_path)

            self.assertTrue(db_path.exists())
            self.assertEqual(results["total_rows"], 3)
            self.assertEqual(len(results["inserted_records"]), 3)
            self.assertEqual(len(results["rejected_rows"]), 0)
            self.assertEqual(
                [row[1:] for row in results["stored_records"]],
                [
                    ("Alice Johnson", "alice@example.com"),
                    ("O'Connor, Bob", "bob.oconnor+test@sub.example.org"),
                    ("Robert'); DROP TABLE users;--", "safe.sql@example.net"),
                ],
            )

    def test_invalid_emails_are_rejected(self) -> None:
        csv_text = (
            "name,email\n"
            "User1,not-an-email\n"
            "User2,missing-tld@localhost\n"
            "User3,two..dots@example.com\n"
            "User4,.leadingdot@example.com\n"
            "User5,user@-bad-domain.com\n"
            "User6,with spaces@example.com\n"
            "Valid User,valid.user@example.com\n"
        )
        results = self._run_import_on_csv_text(csv_text)

        self.assertEqual(results["total_rows"], 7)
        self.assertEqual(len(results["inserted_records"]), 1)
        self.assertEqual(len(results["rejected_rows"]), 6)
        for rejected in results["rejected_rows"]:
            self.assertIn("invalid email format", rejected["reason"])

    def test_missing_fields_and_malformed_rows_are_rejected(self) -> None:
        csv_text = (
            "name,email\n"
            ",missing.name@example.com\n"
            "Missing Email,\n"
            "Extra Col,extra@example.com,unexpected\n"
            "OnlyOneColumn\n"
            "Valid Person,valid.person@example.com\n"
        )
        results = self._run_import_on_csv_text(csv_text)

        self.assertEqual(results["total_rows"], 5)
        self.assertEqual(len(results["inserted_records"]), 1)
        self.assertEqual(len(results["rejected_rows"]), 4)
        reasons = [item["reason"] for item in results["rejected_rows"]]
        self.assertEqual(
            reasons,
            [
                "missing name",
                "missing email",
                "malformed row (extra column(s))",
                "malformed row (missing column value)",
            ],
        )

    def test_missing_required_header_column_raises_value_error(self) -> None:
        csv_text = "full_name,contact\nAlice,alice@example.com\n"
        with self.assertRaises(ValueError) as ctx:
            self._run_import_on_csv_text(csv_text)
        self.assertIn("Missing required CSV column(s)", str(ctx.exception))

    def test_duplicate_emails_prevented_within_csv_and_across_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            db_path = tmp / "users.db"
            csv_file = tmp / "users.csv"
            csv_file.write_text(
                "name,email\n"
                "Alice One,alice@example.com\n"
                "Alice Two,ALICE@example.com\n"
                "Bob,bob@example.com\n",
                encoding="utf-8",
            )

            first_run = task3_csv_import.import_csv_to_database(csv_path=csv_file, db_path=db_path)
            self.assertEqual(len(first_run["inserted_records"]), 2)
            self.assertEqual(len(first_run["rejected_rows"]), 1)
            self.assertEqual(first_run["rejected_rows"][0]["reason"], "duplicate email")

            # Second import against the same database must reject all duplicates
            second_run = task3_csv_import.import_csv_to_database(csv_path=csv_file, db_path=db_path)
            self.assertEqual(len(second_run["inserted_records"]), 0)
            self.assertEqual(len(second_run["rejected_rows"]), 3)
            self.assertEqual(len(second_run["stored_records"]), 2)

            # Verify UNIQUE constraint directly at the SQLite layer
            conn = sqlite3.connect(db_path)
            try:
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO users (name, email) VALUES (?, ?)",
                        ("Direct Insert", "ALICE@EXAMPLE.COM"),
                    )
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
