import os
import requests
import time
from typing import Optional, Iterator


class OllamaClient:
    def __init__(self, base_url: Optional[str] = None, max_retries: int = 2):
        self.base_url = base_url or os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        self.max_retries = max_retries

    def call(self, model: str, prompt: str) -> str:
        # Synchronous call with simple retry logic
        url = f"{self.base_url}/api/generate"
        payload = {"model": model, "prompt": prompt, "stream": False}
        attempt = 0
        while attempt <= self.max_retries:
            try:
                r = requests.post(url, json=payload, timeout=60)
                r.raise_for_status()
                data = r.json()
                return data.get("response", data.get("text", ""))
            except Exception:
                attempt += 1
                time.sleep(0.5 * attempt)
        return ""

    def stream(self, model: str, prompt: str) -> Iterator[str]:
        # Attempt to stream from Ollama if supported; else yield the full response
        url = f"{self.base_url}/api/generate"
        payload = {"model": model, "prompt": prompt, "stream": True}
        try:
            with requests.post(url, json=payload, stream=True, timeout=60) as r:
                r.raise_for_status()
                for chunk in r.iter_lines(decode_unicode=True):
                    if chunk:
                        yield chunk
        except Exception:
            full = self.call(model, prompt)
            if full:
                yield full
