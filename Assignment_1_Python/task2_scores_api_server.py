"""
Assignment 1 - Task 2: Local Student Test Scores REST API Server

Serves student test score records from Assignment_1_Python/data/student_scores.json
over HTTP so task2_student_scores.py can retrieve them via a real REST API call.
"""

import argparse
import json
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify

# Resolve the JSON data file relative to this script's directory
DATA_PATH = Path(__file__).resolve().parent / "data" / "student_scores.json"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000

app = Flask(__name__)


def load_scores_data(data_path: Path = DATA_PATH) -> dict[str, Any]:
    """Read and parse student score JSON data from disk."""
    with data_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if not isinstance(payload, dict) or not isinstance(payload.get("students"), list):
        raise ValueError("Dataset must be a JSON object containing a 'students' list.")

    return payload


@app.get("/health")
def health_check() -> tuple[Response, int]:
    """Simple health endpoint to verify that the local API server is running."""
    return jsonify({"status": "ok"}), 200


@app.get("/api/scores")
def get_student_scores() -> tuple[Response, int]:
    """Return student test score records as JSON."""
    try:
        data = load_scores_data(DATA_PATH)
        return jsonify(data), 200
    except FileNotFoundError:
        return jsonify({"error": f"Data file not found: {DATA_PATH.name}"}), 500
    except (json.JSONDecodeError, ValueError) as exc:
        return jsonify({"error": f"Invalid student scores dataset: {exc}"}), 500


def parse_args() -> argparse.Namespace:
    """Parse optional host and port arguments for the local API server."""
    parser = argparse.ArgumentParser(
        description="Run the local Student Test Scores REST API server."
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help="Host interface to bind")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port to listen on")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    print(f"Starting Student Scores API server at http://{args.host}:{args.port}")
    print(f"Serving endpoint: http://{args.host}:{args.port}/api/scores")
    app.run(host=args.host, port=args.port, debug=False, use_reloader=False)
