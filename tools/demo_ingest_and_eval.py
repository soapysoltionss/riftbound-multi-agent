"""Demo: ingest sample cards into Qdrant (if available) and run evaluation report.

This script is intentionally tolerant: it will skip ingestion when qdrant-client is not present
and still run the evaluation locally using the in-memory fallback retrieval.
"""
import subprocess
import os
from src.evaluation.evaluator import run_evaluation_and_report


def try_ingest():
    try:
        subprocess.run(["python", "tools/ingest_qdrant.py", "data/cards_sample_full.csv", "--allow-fail"], check=True)
    except Exception:
        print("Ingest step failed or qdrant unavailable; continuing with in-memory retrieval.")


def main():
    try_ingest()
    report = run_evaluation_and_report("data/evaluation_set.csv", out_path="evaluation_report.json")
    print("Evaluation report:")
    import json

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
