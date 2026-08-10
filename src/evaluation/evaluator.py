import csv
from typing import List, Dict, Any
from src.integrations.ollama_client import OllamaClient
from src.utils.structured_output import enforce_structured_output


def load_evaluation_set(path: str) -> List[Dict[str, str]]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def simple_judge(predicted_intent: str, expected_intent: str) -> bool:
    return predicted_intent == expected_intent


def llm_as_judge(prediction: Dict[str, str], expected: Dict[str, str]) -> bool:
    # Build a small JSON-based prompt and ask the local Ollama judge to validate correctness.
    # Note: keep JSON schema description simple and valid across Python versions
    prompt = "Given prediction: {}\nExpected: {}\nIs the prediction correct? Respond with a JSON object like {\"correct\": true}.".format(prediction, expected)
    ok, data = enforce_structured_output(prompt, model="llama3")
    if ok and isinstance(data, dict):
        return bool(data.get("correct", False))
    return simple_judge(prediction.get("primary_intent", ""), expected.get("expected_primary_intent", ""))


def run_evaluation_and_report(evaluation_csv_path: str, out_path: str = "evaluation_report.json") -> Dict[str, Any]:
    rows = load_evaluation_set(evaluation_csv_path)
    total = 0
    correct = 0
    per_intent = {}
    from src.agents.orchestrator import run_agent_mesh

    for r in rows:
        total += 1
        prompt = r.get("prompt")
        expected = r
        res = run_agent_mesh(prompt)
        predicted_intent = res.get("routing", {}).get("primary_intent")
        ok = simple_judge(predicted_intent, expected.get("expected_primary_intent"))
        if ok:
            correct += 1
        per_intent.setdefault(expected.get("expected_primary_intent"), {"total": 0, "correct": 0})
        per_intent[expected.get("expected_primary_intent")]["total"] += 1
        if ok:
            per_intent[expected.get("expected_primary_intent")]["correct"] += 1

    report = {"total": total, "correct": correct, "accuracy": correct / total if total else 0.0, "per_intent": per_intent}
    try:
        import json

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    except Exception:
        pass
    return report
