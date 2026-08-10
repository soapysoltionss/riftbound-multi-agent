"""
Unified LLM client: Gemini (primary, native SDK) → Groq (fallback).

Priority:
  1. Gemini 2.5 Flash via google-generativeai SDK — higher free-tier quota
     than the OpenAI-compat endpoint.  Set GOOGLE_API_KEY.
  2. Groq — set GROQ_API_KEY.  6k req/day, ~4 req/min burst limit.
"""
import os
import time
import requests

_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
_GROQ_API_BASE = "https://api.groq.com/openai/v1"
_GROQ_MODEL    = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
_OLLAMA_BASE   = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
_OLLAMA_MODEL  = os.environ.get("OLLAMA_MODEL", "llama3.2")


def _call_gemini_native(prompt: str, api_key: str) -> str:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=_GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.3, max_output_tokens=1024),
    )
    return response.text


def _call_groq(prompt: str, api_key: str) -> str:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": _GROQ_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 1024,
    }
    r = requests.post(f"{_GROQ_API_BASE}/chat/completions", headers=headers, json=payload, timeout=30)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def _call_ollama(prompt: str) -> str:
    payload = {"model": _OLLAMA_MODEL, "prompt": prompt, "stream": False}
    r = requests.post(f"{_OLLAMA_BASE}/api/generate", json=payload, timeout=120)
    r.raise_for_status()
    return r.json().get("response", "")


def call_llm(prompt: str, max_retries: int = 2) -> str:
    """Gemini → Groq → Ollama. Returns empty string on total failure."""

    # 1. Gemini (native SDK, higher free quota)
    gemini_key = os.environ.get("GOOGLE_API_KEY", "")
    if gemini_key:
        for attempt in range(max_retries + 1):
            try:
                return _call_gemini_native(prompt, gemini_key)
            except Exception as e:
                if attempt < max_retries:
                    time.sleep(1 * (attempt + 1))
                else:
                    print(f"[llm_client] Gemini failed ({e}), falling back to Groq")

    # 2. Groq fallback
    groq_key = os.environ.get("GROQ_API_KEY", "")
    if groq_key:
        for attempt in range(max_retries + 1):
            try:
                return _call_groq(prompt, groq_key)
            except Exception as e:
                if attempt < max_retries:
                    time.sleep(1 * (attempt + 1))
                else:
                    print(f"[llm_client] Groq failed ({e}), falling back to Ollama")

    # 3. Ollama last resort
    for attempt in range(max_retries + 1):
        try:
            return _call_ollama(prompt)
        except Exception as e:
            if attempt < max_retries:
                time.sleep(1 * (attempt + 1))
            else:
                print(f"[llm_client] Ollama also failed ({e})")

    return ""
