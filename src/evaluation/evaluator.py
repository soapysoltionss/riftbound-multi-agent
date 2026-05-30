import csv
from typing import List, Dict


def load_evaluation_set(path: str) -> List[Dict[str, str]]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def simple_judge(predicted_intent: str, expected_intent: str) -> bool:
    return predicted_intent == expected_intent
