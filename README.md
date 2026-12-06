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

---

## Assignment 1 — Task 2: Data Processing and Visualization

This task fetches student test score data from a REST API, validates and cleans missing or invalid scores, calculates each student's average score, and saves a Matplotlib bar chart inside `Assignment_1_Python/charts/student_average_scores.png`.

### API Design & Assumption

- Because the assignment does not specify an external API URL for student test scores, a lightweight local Flask REST API server (`Assignment_1_Python/task2_scores_api_server.py`) is provided.
- The API server reads `Assignment_1_Python/data/student_scores.json` and exposes `GET /api/scores` (and `GET /health`) at `http://127.0.0.1:5000`.
- The client script (`Assignment_1_Python/task2_student_scores.py`) strictly retrieves data over HTTP from the API (with no hardcoded fallback data) and validates that scores are finite numbers in the range `0` to `100`. You can also point it to any compatible API endpoint using `--api-url <URL>` or the `SCORES_API_URL` environment variable.

### 1. Start the Local API Server

In your first terminal (from the repository root):

```bash
python Assignment_1_Python/task2_scores_api_server.py
```

Wait until it prints that the server is running on `http://127.0.0.1:5000`.

### 2. Run the Client & Generate the Chart

In a second terminal (from the repository root):

```bash
python Assignment_1_Python/task2_student_scores.py
```

The client will:
1. Fetch student scores from `http://127.0.0.1:5000/api/scores`.
2. Ignore any missing or invalid score entries (printing clear warnings) and compute each student's average score.
3. Generate and save the bar chart at `Assignment_1_Python/charts/student_average_scores.png`.

