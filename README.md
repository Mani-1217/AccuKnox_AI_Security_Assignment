# AccuKnox AI Security Engineer Trainee Assignment

## Assignment 1 — Task 1: API Data Retrieval and Storage

This task fetches book records (`title`, `author`, and `publication_year`) from the public Crossref Works REST API, stores them in a local SQLite database at `Assignment_1_Python/database/books.db`, and displays the stored records in a formatted terminal table.

### Prerequisites

- Python 3.10 or higher

### 1. Install Dependencies

From the repository root (`AccuKnox_AI_Security_Assignment`), install the required Python packages:

```bash
python -m pip install -r requirements.txt
```

*(Optional)* If you prefer using a virtual environment:

```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

python -m pip install -r requirements.txt
```

### 2. Execute the Script

Run the script from the repository root:

```bash
python Assignment_1_Python/task1_books_api.py
```

The script automatically creates `Assignment_1_Python/database/books.db` if it does not exist, inserts newly fetched book records (skipping duplicates across repeated runs), and prints all stored records from SQLite.
