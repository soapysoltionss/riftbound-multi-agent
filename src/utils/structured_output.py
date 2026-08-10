from typing import Callable, Tuple, Any, Optional
from src.utils.retry_json import safe_parse_json, build_retry_prompt
from src.integrations.llm_client import call_llm as _default_call_llm


def enforce_structured_output(
    prompt: str, model: str = "llama3.2", max_retries: int = 2, call_llm: Optional[Callable[[str, str], str]] = None
) -> Tuple[bool, Any]:
    # Use the unified Gemini→Groq→Ollama client; ignore the model arg (set via env var)
    _call = lambda _model, _prompt: (call_llm(_prompt) if call_llm else _default_call_llm(_prompt))
    # Append instruction so Gemini/Groq don't wrap output in markdown fences
    full_prompt = prompt + "\n\nIMPORTANT: Respond with raw JSON only. No markdown, no code fences, no explanation."
    last_output = _call(model, full_prompt)
    ok, data = safe_parse_json(last_output)
    attempts = 0
    while not ok and attempts < max_retries:
        attempts += 1
        retry_prompt = build_retry_prompt(prompt, last_output)
        last_output = _call(model, retry_prompt)
        ok, data = safe_parse_json(last_output)
    return ok, data
