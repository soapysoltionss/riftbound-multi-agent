# Riftbound Multi-Agent System — Full Integration Guide

> **Stack:** FastAPI · Pydantic v2 · Qdrant · Ollama · LangChain · LlamaIndex · Vite/React  
> **Python:** 3.9+ · **Repo:** `soapysoltionss/riftbound-multi-agent`

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Repository Structure](#2-repository-structure)
3. [Data Pipeline](#3-data-pipeline)
4. [Backend Setup](#4-backend-setup)
5. [Agent System](#5-agent-system)
6. [Retrieval & RAG](#6-retrieval--rag)
7. [Connecting Ollama (LLM)](#7-connecting-ollama-llm)
8. [Connecting Qdrant (Vector DB)](#8-connecting-qdrant-vector-db)
9. [Frontend Setup](#9-frontend-setup)
10. [Docker Compose (Full Stack)](#10-docker-compose-full-stack)
11. [API Reference](#11-api-reference)
12. [Evaluation](#12-evaluation)
13. [Environment Variables](#13-environment-variables)
14. [Roadmap](#14-roadmap)

---

## 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                    Vite / React UI                       │
│              localhost:5173  →  /api  proxy              │
└────────────────────┬────────────────────────────────────┘
                     │ HTTP POST /api/v1/agent/predict
┌────────────────────▼────────────────────────────────────┐
│              FastAPI  (127.0.0.1:8000)                   │
│  POST /api/v1/agent/predict   GET /api/health            │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│                   Orchestrator                           │
│  1. Rewrite/sanitise query                               │
│  2. Route to agent(s)  ─────────────────────────────┐   │
│  3. Merge responses                                  │   │
└──────────────────────────────────────────────────────┘   │
                                                           │
       ┌───────────────┬──────────────┬────────────────────┘
       │               │              │
┌──────▼──────┐ ┌──────▼──────┐ ┌────▼──────────┐
│ Deck Build  │ │Collectibility│ │  Marketplace  │
│   Agent     │ │   Agent      │ │    Agent      │
└──────┬──────┘ └──────┬───────┘ └────┬──────────┘
       │               │              │
       └───────────────┴──────────────┘
                       │ context injection
┌──────────────────────▼──────────────────────────────────┐
│              Retrieval Service                           │
│  ┌────────────────────┐   ┌──────────────────────────┐  │
│  │  In-memory fallback│   │   Qdrant vector search   │  │
│  │  (CSV token-match) │   │   (when running)         │  │
│  └────────────────────┘   └──────────────────────────┘  │
└──────────────────────────────────────────────────────────┘
                       │ card context
┌──────────────────────▼──────────────────────────────────┐
│                  Ollama LLM                              │
│  llama3.2 / mistral / any model  (localhost:11434)       │
└──────────────────────────────────────────────────────────┘
```

**Request flow:**
1. User submits a question from the UI
2. FastAPI receives it at `/api/v1/agent/predict`
3. Orchestrator rewrites the query, classifies intent (DECK_BUILDING / COLLECTIBILITY / MARKET_ECONOMY)
4. The matched agent calls the Retrieval Service to fetch relevant card context
5. That context is injected into a prompt sent to Ollama
6. The structured response is returned to the UI as JSON

---

## 2. Repository Structure

```
riftbound-multi-agent/
├── data/
│   ├── riftbound_cards.db        # SQLite — source of truth (950 cards)
│   ├── cards_sample_full.csv     # Flat CSV loaded by retrieval service
│   ├── cards_sample.csv          # Curated regionals test deck
│   └── evaluation_set.csv        # Ground-truth Q&A pairs for eval
├── src/
│   ├── main.py                   # FastAPI app entry point
│   ├── agents/
│   │   ├── orchestrator.py       # Routes queries to the right agent(s)
│   │   ├── deck_building.py      # Deck recommendation agent
│   │   ├── collectibility.py     # Card value & collectibility agent
│   │   └── marketplace.py        # Buy/sell/hold market agent
│   ├── database/
│   │   ├── qdrant_client.py      # Qdrant wrapper
│   │   └── retrieval.py          # Hybrid search (vector + token fallback)
│   ├── integrations/
│   │   ├── ollama_client.py      # Ollama HTTP client
│   │   ├── langchain_adapter.py  # LangChain chain builder
│   │   └── llama_index_adapter.py
│   ├── schemas/
│   │   └── pydantic_models.py    # All request/response models
│   └── utils/
│       ├── query_rewrite.py      # Query sanitisation + summarisation
│       ├── structured_output.py  # JSON extraction from LLM output
│       └── retry_json.py         # Retry loop for malformed LLM JSON
├── tools/
│   ├── scrape_cards.py           # Gallery scraper → SQLite → CSV
│   ├── ingest_qdrant.py          # Embed + upload CSV into Qdrant
│   └── demo_ingest_and_eval.py   # End-to-end demo script
├── tests/
│   ├── conftest.py
│   ├── test_agents.py
│   └── test_utils.py
├── ui/
│   ├── src/
│   │   ├── App.jsx               # Main chat interface
│   │   └── main.jsx
│   └── vite.config.ts            # Dev proxy: /api → 127.0.0.1:8000
├── docs/
│   ├── SCRAPING.md               # How the card data was scraped
│   └── INTEGRATION.md            # This file
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

---

## 3. Data Pipeline

### 3.1 Scrape cards from the official gallery

```bash
# First time or after a new set releases
.venv/bin/python tools/scrape_cards.py
```

This fetches `https://riftbound.leagueoflegends.com/en-us/card-gallery/`, extracts the embedded `__NEXT_DATA__` JSON, and writes:
- `data/riftbound_cards.db` — SQLite with 950+ cards across Origins, Spiritforged, Unleashed, Proving Grounds
- `data/cards_sample_full.csv` — flat CSV used by the retrieval service

Card schema:

| Column | Example |
|--------|---------|
| `card_id` | `unl-001-219` |
| `name` | `Arena Kingpin` |
| `type` | `Unit` |
| `set` | `Unleashed` |
| `rarity` | `Common` |
| `keywords` | `Deflect,Ganking` |
| `ability` | `[Deflect] When I move, Add 1 Action.` |
| `might` | `3` |
| `energy` | `2` |
| `tags` | `Unleashed` |
| `public_code` | `UNL-001/219` |

### 3.2 Ingest into Qdrant (optional, improves search quality)

```bash
.venv/bin/python tools/ingest_qdrant.py
```

Requires Qdrant to be running (see §8). Embeddings use `all-MiniLM-L6-v2` by default; swap the model in `tools/ingest_qdrant.py`.

---

## 4. Backend Setup

### 4.1 Install Python dependencies

```bash
cd riftbound-multi-agent
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

pip install fastapi==0.111.0 "uvicorn[standard]==0.29.0" pydantic==2.6.1 \
            requests==2.31.0 qdrant-client==1.9.1 \
            sentence-transformers langchain langchain-community \
            llama-index beautifulsoup4
```

Or install from the lockfile:

```bash
pip install -r requirements.txt
```

### 4.2 Run the backend

```bash
.venv/bin/python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

Verify:

```bash
curl -s http://127.0.0.1:8000/api/health
# → {"status":"ok"}
```

> **Note:** `--reload` watches for file changes. The backend auto-restarts when you edit any `src/` file.

---

## 5. Agent System

### 5.1 Orchestrator (`src/agents/orchestrator.py`)

The orchestrator is the single entry point called by FastAPI. It:

1. **Rewrites** the query via `query_rewrite.py` (strips noise, normalises card names)
2. **Routes** to one or more agents based on intent keywords:
   - `sell / market / price / hold / buy` → `marketplace_agent`
   - `deck / synergy / win / build` → `deck_building_agent`
   - everything else → `collectibility_agent`
3. **Merges** the agent responses into a single JSON envelope

```python
# src/agents/orchestrator.py — routing logic
def _simple_route(prompt: str) -> dict:
    p = prompt.lower()
    if any(w in p for w in ["sell", "market", "price", "hold", "buy"]):
        return {"primary_intent": "MARKET_ECONOMY", "target_agents": ["marketplace_agent"], ...}
    if any(w in p for w in ["deck", "win", "synergy", "build"]):
        return {"primary_intent": "DECK_BUILDING", "target_agents": ["deck_building_agent"], ...}
    return {"primary_intent": "COLLECTIBILITY", "target_agents": ["collectibility_agent"], ...}
```

**To add a new agent:** register it in `orchestrator.py`'s dispatch block and create a matching file in `src/agents/`.

### 5.2 Deck Building Agent (`src/agents/deck_building.py`)

Accepts a query, retrieves relevant cards, returns:

```json
{
  "recommended_additions": ["Master Yi - Wuju Bladesman (OGS-019)", "..."],
  "synergy_score": 8.4,
  "weakness_analysis": "Weak to hard removal...",
  "tactical_guide": "Play Yi early to stack Wuju counters..."
}
```

### 5.3 Collectibility Agent (`src/agents/collectibility.py`)

Returns card investment signals:

```json
{
  "card_id": "OGS-019",
  "rarity_tier": "RARE",
  "scarcity_score": 0.91,
  "historical_volatility": 0.18,
  "evaluation_summary": "..."
}
```

### 5.4 Marketplace Agent (`src/agents/marketplace.py`)

Returns market actions:

```json
{
  "action": "BUY",
  "confidence": 0.87,
  "price_target": 22.50,
  "rationale": "...",
  "market_note": "Flash (OGS-011) undervalued at $2.97"
}
```

### 5.5 Pydantic Schemas (`src/schemas/pydantic_models.py`)

All agent I/O is validated by Pydantic v2 models. Add new fields here first, then update the agent that produces them.

---

## 6. Retrieval & RAG

### 6.1 How it works

`src/database/retrieval.py` provides the `RetrievalService` class:

```python
svc = RetrievalService()

# Returns formatted card context string ready for prompt injection
context = svc.get_card_context("units with Ganking", top_k=5)
```

**Search priority:**
1. **Qdrant vector search** — if Qdrant is reachable and the collection exists, uses semantic similarity
2. **In-memory token-overlap fallback** — BM25-style scoring over the 950-card CSV corpus, zero extra services required

### 6.2 Wiring context into an agent

```python
# Inside any agent file
from src.database.retrieval import RetrievalService

_retrieval = RetrievalService()

def deck_building_agent(query: str) -> dict:
    context = _retrieval.get_card_context(query, top_k=5)
    prompt = f"""
    You are a Riftbound deck-building expert.

    Relevant cards:
    {context}

    User question: {query}

    Respond with JSON: {{"recommended_additions": [...], "synergy_score": ..., ...}}
    """
    # Pass to Ollama (see §7)
    ...
```

### 6.3 Refreshing the corpus

After running `scrape_cards.py`, the retrieval service picks up the new CSV automatically on next startup (no code changes needed).

---

## 7. Connecting Ollama (LLM)

### 7.1 Install Ollama

```bash
# macOS
brew install ollama

# Or download from https://ollama.com
```

### 7.2 Pull a model

```bash
ollama pull llama3.2        # ~2 GB, good balance
# or
ollama pull mistral         # ~4 GB, stronger reasoning
# or
ollama pull gemma3:4b       # ~2.5 GB, fast on Apple Silicon
```

### 7.3 Start Ollama

```bash
ollama serve
# Listens on http://localhost:11434
```

### 7.4 Set the env var

```bash
export OLLAMA_BASE_URL=http://localhost:11434
export OLLAMA_MODEL=llama3.2
```

### 7.5 Use in an agent

```python
from src.integrations.ollama_client import OllamaClient
import os

_llm = OllamaClient()

def deck_building_agent(query: str) -> dict:
    context = _retrieval.get_card_context(query)
    prompt = build_prompt(query, context)
    raw = _llm.call(model=os.environ.get("OLLAMA_MODEL", "llama3.2"), prompt=prompt)
    return parse_json_response(raw)   # uses src/utils/retry_json.py
```

### 7.6 Structured output parsing

Ollama doesn't guarantee JSON output. Use the retry wrapper:

```python
from src.utils.retry_json import retry_json_parse

result = retry_json_parse(
    llm_fn=lambda p: _llm.call("llama3.2", p),
    prompt=prompt,
    expected_keys=["recommended_additions", "synergy_score"],
    max_retries=3,
)
```

---

## 8. Connecting Qdrant (Vector DB)

### 8.1 Start Qdrant locally

```bash
docker run -p 6333:6333 -p 6334:6334 \
  -v $(pwd)/data/qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```

Or via Docker Compose (see §10).

### 8.2 Ingest cards

```bash
export QDRANT_URL=http://localhost:6333
.venv/bin/python tools/ingest_qdrant.py
```

This:
1. Reads `data/cards_sample_full.csv`
2. Embeds each card's `name + keywords + ability` text with `sentence-transformers/all-MiniLM-L6-v2`
3. Upserts vectors into a Qdrant collection named `riftbound_cards`

### 8.3 Verify

```bash
curl http://localhost:6333/collections/riftbound_cards
# → {"result":{"name":"riftbound_cards","vectors_count":950,...}}
```

Once Qdrant is running and the collection exists, `RetrievalService` automatically uses vector search instead of the token-overlap fallback.

---

## 9. Frontend Setup

### 9.1 Install Node dependencies

```bash
cd ui
npm install
```

### 9.2 Dev server

```bash
npm run dev
# → http://localhost:5173
```

The Vite proxy in `ui/vite.config.ts` forwards all `/api` requests to the FastAPI backend:

```typescript
server: {
  proxy: {
    '/api': {
      target: 'http://127.0.0.1:8000',
      changeOrigin: true,
      secure: false,
    }
  }
}
```

> **Troubleshooting 404s:** Make sure the backend is bound to `127.0.0.1:8000` (not `0.0.0.0` or `localhost`) since macOS may resolve `localhost` to `::1` (IPv6) while the backend listens on IPv4.

### 9.3 Making a query from the UI

```javascript
// ui/src/App.jsx
const response = await fetch('/api/v1/agent/predict', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ prompt: userInput }),
});
const data = await response.json();
```

---

## 10. Docker Compose (Full Stack)

```bash
# Build and start everything: API + Qdrant + UI
docker compose up --build
```

Services:

| Service | Port | Description |
|---------|------|-------------|
| `api` | 8000 | FastAPI backend |
| `qdrant` | 6333 | Vector database |
| `ui` | 5173 | Vite dev server (optional) |

Environment variables are passed via `docker-compose.yml`. Override with a `.env` file.

---

## 11. API Reference

### `GET /api/health`

```bash
curl http://127.0.0.1:8000/api/health
```

```json
{ "status": "ok" }
```

---

### `POST /api/v1/agent/predict`

**Request:**

```json
{ "prompt": "build me a Ganking deck with Rengar" }
```

**Response:**

```json
{
  "status": "success",
  "data": {
    "routing": {
      "primary_intent": "DECK_BUILDING",
      "target_agents": ["deck_building_agent"],
      "sanatized_query": "build me a ganking deck with rengar"
    },
    "agent_responses": {
      "deck_building_agent": {
        "recommended_additions": [
          "Rengar, Unseen (UNL-019)",
          "Rengar, Trophy Hunter (UNL-020)",
          "Jhin, Murderous Artist (UNL-021)",
          "Nilah, Joyful Ascetic (UNL-032)",
          "Vault Breaker (UNL-055)"
        ],
        "synergy_score": 9.1,
        "weakness_analysis": "Weak to Stun chains (Back Off, Vex Apathetic).",
        "tactical_guide": "Open with Rengar Unseen to threaten every lane..."
      }
    },
    "summary": "build me a Ganking deck with Rengar"
  }
}
```

**Intent routing:**

| Keywords in prompt | `primary_intent` | Agent called |
|--------------------|-----------------|--------------|
| `sell`, `buy`, `price`, `hold`, `market` | `MARKET_ECONOMY` | `marketplace_agent` |
| `deck`, `build`, `synergy`, `win` | `DECK_BUILDING` | `deck_building_agent` |
| anything else | `COLLECTIBILITY` | `collectibility_agent` |

---

## 12. Evaluation

Run the automated eval against `data/evaluation_set.csv`:

```bash
.venv/bin/python -m pytest tests/ -v
```

Or run the full demo pipeline:

```bash
.venv/bin/python tools/demo_ingest_and_eval.py
```

The evaluator scores each response on:
- **Accuracy** — does the answer reference real Riftbound card names?
- **Intent match** — was the correct agent called?
- **JSON validity** — did the agent return parseable structured output?

---

## 13. Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address |
| `OLLAMA_MODEL` | `llama3.2` | Model to use for all agents |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant server address |
| `QDRANT_COLLECTION` | `riftbound_cards` | Collection name |
| `RAG_TOP_K` | `5` | Number of cards retrieved per query |
| `LOG_LEVEL` | `INFO` | Python logging level |

Create a `.env` file in the project root and these are loaded automatically (add `python-dotenv` to requirements if not present).

---

## 14. Roadmap

| Status | Feature |
|--------|---------|
| ✅ | FastAPI backend + health endpoint |
| ✅ | Three specialist agents (deck, collectibility, market) |
| ✅ | Pydantic v2 schemas for all I/O |
| ✅ | 950-card database from official gallery (SQLite + CSV) |
| ✅ | In-memory token-overlap RAG fallback |
| ✅ | Vite UI with `/api` proxy |
| ⬜ | Wire Ollama into agents (replace fallback responses with real LLM) |
| ⬜ | Sentence-transformer embeddings + Qdrant ingest |
| ⬜ | Semantic vector search replacing token-overlap |
| ⬜ | LangChain chain for multi-turn conversation history |
| ⬜ | Price feed integration (riftbound.gg scraper) |
| ⬜ | Scheduled re-scrape on new set release |
| ⬜ | Authentication + user deck persistence |
| ⬜ | Production deployment (Railway / Fly.io) |

---

## Quick Start (TL;DR)

```bash
# 1. Clone and set up Python
git clone https://github.com/soapysoltionss/riftbound-multi-agent
cd riftbound-multi-agent
python3 -m venv .venv && source .venv/bin/activate
pip install fastapi==0.111.0 "uvicorn[standard]==0.29.0" pydantic==2.6.1 requests==2.31.0

# 2. Scrape card data (950 cards → SQLite + CSV)
pip install beautifulsoup4
python tools/scrape_cards.py

# 3. Start backend
.venv/bin/python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# 4. In a new terminal, start frontend
cd ui && npm install && npm run dev

# 5. Test
curl -s -X POST http://127.0.0.1:8000/api/v1/agent/predict \
  -H "Content-Type: application/json" \
  -d '{"prompt":"what units have Ganking?"}' | python3 -m json.tool

# 6. Open browser
open http://localhost:5173
```
