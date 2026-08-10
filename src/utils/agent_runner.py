from typing import Any, Type, Tuple
from src.utils.structured_output import enforce_structured_output
from pydantic import BaseModel


def run_agent_with_schema(prompt: str, schema: Type[BaseModel], model: str = "llama3.2") -> Tuple[bool, Any]:
    """Call an LLM and enforce the response conforms to the given Pydantic schema.

    Returns (ok, parsed_data). If LLM not available or parsing fails, returns (False, None).
    """
    ok, data = enforce_structured_output(prompt, model=model)
    if not ok:
        return False, None
    try:
        parsed = schema.model_validate(data)
        return True, parsed.model_dump()
    except Exception:
        return False, None
