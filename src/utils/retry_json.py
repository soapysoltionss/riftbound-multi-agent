import json
import re
from typing import Tuple


def _strip_fences(s: str) -> str:
    """Strip markdown code fences that LLMs like Gemini wrap JSON in."""
    s = s.strip()
    # Remove ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", s)
    if match:
        return match.group(1).strip()
    # Remove single backtick wrapping
    if s.startswith("`") and s.endswith("`"):
        return s.strip("`").strip()
    return s


def safe_parse_json(s: str) -> Tuple[bool, dict]:
    try:
        return True, json.loads(s)
    except Exception:
        pass
    # Try after stripping markdown fences
    try:
        return True, json.loads(_strip_fences(s))
    except Exception:
        pass
    # Last resort: find the first { ... } block in the string
    try:
        match = re.search(r"\{[\s\S]*\}", s)
        if match:
            return True, json.loads(match.group(0))
    except Exception:
        pass
    return False, {}


def build_retry_prompt(original_prompt: str, last_output: str) -> str:
    return (
        "The previous model output could not be parsed as valid JSON. "
        "Output ONLY a raw JSON object with no markdown fences or explanation.\n"
        "Original prompt: "
        + original_prompt
        + "\nPrevious output:\n"
        + last_output
    )
