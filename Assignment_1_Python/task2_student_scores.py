"""
Assignment 1 - Task 2: Data Processing and Visualization

Fetches student test score data from a REST API, validates and cleans the
scores, calculates each student's average score, and saves a Matplotlib bar
chart inside Assignment_1_Python/charts/.
"""

import argparse
import math
import os
from pathlib import Path
import sys
from typing import Any

import matplotlib

# Use a non-interactive backend so chart generation works cleanly in headless/CLI runs
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests

# Assumption: Because the assignment does not specify an external URL,
# this client connects to the local REST API served by task2_scores_api_server.py.
DEFAULT_API_URL = os.environ.get("SCORES_API_URL", "http://127.0.0.1:5000/api/scores")
REQUEST_TIMEOUT = 15
MIN_SCORE = 0.0
MAX_SCORE = 100.0

# Save the generated bar chart inside Assignment_1_Python/charts/
CHART_PATH = Path(__file__).resolve().parent / "charts" / "student_average_scores.png"


def fetch_student_scores(api_url: str = DEFAULT_API_URL, timeout: int = REQUEST_TIMEOUT) -> list[Any]:
    """Fetch raw student score records from the REST API with explicit error handling."""
    try:
        response = requests.get(api_url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError(f"API request timed out after {timeout} seconds ({api_url}).") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError(
            f"Could not connect to API at {api_url}. "
            "Start the local API server first: python Assignment_1_Python/task2_scores_api_server.py"
        ) from exc
    except requests.exceptions.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else "unknown"
        raise RuntimeError(f"API returned HTTP error status {status_code}.") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(f"Unexpected API request failure: {exc}") from exc
    except ValueError as exc:
        raise RuntimeError("API returned invalid JSON data.") from exc

    # Support either {"students": [...]} or a top-level JSON list [...]
    if isinstance(payload, dict) and isinstance(payload.get("students"), list):
        return payload["students"]
    if isinstance(payload, list):
        return payload

    raise RuntimeError("Unexpected API response format: expected a 'students' list.")


def validate_score(raw_score: Any) -> float | None:
    """Return a valid finite score in [0, 100], or None if the value is invalid."""
    # Exclude booleans because bool is a subclass of int in Python
    if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
        return None

    score = float(raw_score)
    if not math.isfinite(score):
        return None
    if score < MIN_SCORE or score > MAX_SCORE:
        return None

    return score


def calculate_student_averages(
    raw_students: list[Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Validate student records and compute each student's average test score."""
    averages: list[dict[str, Any]] = []
    warnings: list[str] = []

    for index, record in enumerate(raw_students, start=1):
        if not isinstance(record, dict):
            warnings.append(f"Record #{index}: skipped because entry is not a JSON object.")
            continue

        raw_name = record.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            warnings.append(f"Record #{index}: skipped due to missing or empty student name.")
            continue
        student_name = raw_name.strip()

        raw_scores = record.get("scores")
        if not isinstance(raw_scores, list):
            warnings.append(f"Student '{student_name}': skipped because 'scores' is missing or not a list.")
            continue

        valid_scores: list[float] = []
        for score_idx, raw_score in enumerate(raw_scores, start=1):
            parsed = validate_score(raw_score)
            if parsed is None:
                warnings.append(
                    f"Student '{student_name}' (score #{score_idx}): "
                    f"ignored invalid/missing score {raw_score!r}."
                )
            else:
                valid_scores.append(parsed)

        if not valid_scores:
            warnings.append(f"Student '{student_name}': skipped because no valid scores remained.")
            continue

        avg_score = round(sum(valid_scores) / len(valid_scores), 2)
        averages.append(
            {
                "name": student_name,
                "average": avg_score,
                "valid_count": len(valid_scores),
                "total_count": len(raw_scores),
            }
        )

    return averages, warnings


def create_average_scores_chart(
    student_averages: list[dict[str, Any]],
    output_path: Path = CHART_PATH,
) -> Path:
    """Generate and save a Matplotlib bar chart showing each student's average score."""
    if not student_averages:
        raise ValueError("Cannot generate chart without at least one valid student average.")

    # Ensure the output charts directory exists before saving
    output_path.parent.mkdir(parents=True, exist_ok=True)

    names = [item["name"] for item in student_averages]
    scores = [item["average"] for item in student_averages]
    overall_avg = sum(scores) / len(scores)

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(names, scores, color="#2E86AB", edgecolor="#1B4F72", width=0.58)

    # Add a horizontal reference line for the overall class average
    ax.axhline(
        overall_avg,
        color="#E67E22",
        linestyle="--",
        linewidth=1.5,
        label=f"Class Average ({overall_avg:.2f})",
    )

    # Label each bar with its exact average score
    for bar, score in zip(bars, scores):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.5,
            f"{score:.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )

    ax.set_title("Student Average Test Scores", fontsize=14, fontweight="bold", pad=14)
    ax.set_xlabel("Student", fontsize=11)
    ax.set_ylabel("Average Score (0-100)", fontsize=11)
    ax.set_ylim(0, 108)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right")
    plt.xticks(rotation=20, ha="right")
    plt.tight_layout()

    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def display_summary(
    student_averages: list[dict[str, Any]],
    warnings: list[str],
    chart_path: Path,
) -> None:
    """Print data validation warnings, average scores table, and chart file location."""
    if warnings:
        print("Data validation warnings:")
        for warning in warnings:
            print(f"  - {warning}")
        print()

    name_w, count_w, avg_w = 22, 14, 10
    separator = f"+-{'-' * name_w}-+-{'-' * count_w}-+-{'-' * avg_w}-+"
    print(separator)
    print(f"| {'Student':<{name_w}} | {'Valid Scores':<{count_w}} | {'Average':<{avg_w}} |")
    print(separator)

    for item in student_averages:
        ratio = f"{item['valid_count']}/{item['total_count']}"
        print(f"| {item['name']:<{name_w}} | {ratio:<{count_w}} | {item['average']:<{avg_w}.2f} |")

    print(separator)
    print(f"Chart saved to: {chart_path}")


def parse_args() -> argparse.Namespace:
    """Parse optional CLI arguments for API URL and output chart path."""
    parser = argparse.ArgumentParser(
        description="Fetch student test scores from API, compute averages, and plot a bar chart."
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help="REST API endpoint returning student score JSON",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=CHART_PATH,
        help="File path where the PNG bar chart will be saved",
    )
    return parser.parse_args()


def main() -> int:
    """Orchestrate API fetch, score averaging, chart creation, and terminal reporting."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args()
    print(f"Fetching student test scores from {args.api_url}...")

    try:
        raw_students = fetch_student_scores(api_url=args.api_url)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    student_averages, warnings = calculate_student_averages(raw_students)
    if not student_averages:
        for warning in warnings:
            print(f"Warning: {warning}", file=sys.stderr)
        print("Error: No valid student score records available to plot.", file=sys.stderr)
        return 1

    try:
        saved_chart = create_average_scores_chart(student_averages, output_path=args.output)
    except OSError as exc:
        print(f"Failed to save chart to {args.output}: {exc}", file=sys.stderr)
        return 1

    display_summary(student_averages, warnings, saved_chart)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
