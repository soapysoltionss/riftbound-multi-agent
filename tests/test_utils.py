from src.database.retrieval import RetrievalService
from src.utils.structured_output import enforce_structured_output


def test_retrieval_fallback():
    r = RetrievalService()
    hits = r.hybrid_search_text("riftbound_cards", "vex foil", top_k=2)
    assert isinstance(hits, list)
    assert len(hits) >= 1


def fake_call(model: str, prompt: str) -> str:
    # Return a valid JSON on the first attempt
    return '{"correct": true}'


def test_enforce_structured_output():
    ok, data = enforce_structured_output("Is this correct?", model="llama3", call_llm=fake_call)
    assert ok is True
    assert data.get("correct") is True


def test_run_evaluation_report():
    from src.evaluation.evaluator import run_evaluation_and_report

    report = run_evaluation_and_report("data/evaluation_set.csv", out_path="/tmp/eval_report.json")
    assert isinstance(report, dict)
    assert "accuracy" in report


def test_ollama_client_call_and_stream(monkeypatch):
    from src.integrations.ollama_client import OllamaClient

    class FakeResponse:
        def __init__(self, text):
            self._text = text

        def json(self):
            return {"text": self._text}

        def raise_for_status(self):
            return

    def fake_post(*args, **kwargs):
        return FakeResponse("hello world")

    monkeypatch.setattr("requests.post", fake_post)
    c = OllamaClient()
    assert c.call("llama3", "hi") == "hello world"

