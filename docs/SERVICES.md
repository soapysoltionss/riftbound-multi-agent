# Services Guide

How to start and stop every service in the Riftbound Multi-Agent stack.

---

## Quick Start (all services)

Open three terminal tabs from the project root:

```bash
# Tab 1 — Ollama (if not already running as a background service)
ollama serve

# Tab 2 — FastAPI backend
cd /path/to/riftbound-multi-agent
.venv/bin/python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# Tab 3 — Vite frontend
cd /path/to/riftbound-multi-agent/ui
npm run dev
```

---

## 1. LLM Provider

The system uses a **Groq → Ollama** fallback chain. Groq is strongly recommended — it's free, runs in the cloud, and is ~10× faster than local Ollama with no GPU/CPU heat.

### Option A — Groq (recommended)

1. Get a free API key at **https://console.groq.com**
2. Add it to your `.env`:
   ```bash
   GROQ_API_KEY=gsk_...
   GROQ_MODEL=llama-3.3-70b-versatile
   ```
3. That's it — no local process needed. The backend picks it up automatically.

Groq free tier: 6,000 requests/day, 500 req/min, 130k token context.

### Option B — Ollama (local fallback)

Only needed if you have no `GROQ_API_KEY`. Runs `llama3.2` locally — uses significant CPU/RAM and heats up your machine.

```bash
brew services start ollama   # start in background
ollama pull llama3.2         # download model (~2 GB)
```

Stop it when not in use:
```bash
brew services stop ollama
```

Default URL: `http://localhost:11434` (override with `OLLAMA_BASE_URL`)

---

## 2. FastAPI Backend

The agent API. Handles routing, RAG retrieval, and LLM orchestration.

### Start

```bash
cd /path/to/riftbound-multi-agent
.venv/bin/python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

`--reload` watches for file changes and restarts automatically (dev only).

For production, drop `--reload`:
```bash
.venv/bin/python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```

### Stop

```bash
Ctrl+C
```

### Health check

```bash
curl http://127.0.0.1:8000/api/health
# → {"status": "ok"}
```

### Test an agent call

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/agent/predict \
  -H "Content-Type: application/json" \
  -d '{"prompt": "what is the best legend in Unleashed?"}' | python3 -m json.tool
```

### Default URL
`http://127.0.0.1:8000`

---

## 3. Vite Frontend

The local dev UI. Proxies `/api` requests to the FastAPI backend.

### Start

```bash
cd /path/to/riftbound-multi-agent/ui
npm run dev
```

> **Note:** Always `cd ui/` first. Running `npm run dev` from the project root will fail — there is no `package.json` in the root.

### Stop

```bash
Ctrl+C
```

### Build for production

```bash
cd /path/to/riftbound-multi-agent/ui
npm run build
# Output goes to ui/dist/
```

### Default URL
`http://localhost:5173` (falls back to `5174` if 5173 is in use)

---

## 4. Data Services (no server required)

These run embedded — no separate process needed.

| Service | Type | Path |
|---|---|---|
| Card database | SQLite (file) | `data/riftbound_cards.db` |
| Tournament database | SQLite (file) | `data/riftdecks_tournaments.db` |
| Events database | SQLite (file) | `data/riftbound_events.db` |
| Card corpus | CSV (in-memory) | `data/cards_sample_full.csv` |

All SQLite databases are read directly by the FastAPI process. No database server needed.

---

## 5. Qdrant Vector DB (optional, not yet active)

Qdrant is in `requirements.txt` but the vector index has not been ingested yet.
The `RetrievalService` falls back to BM25 keyword search automatically when Qdrant is unavailable.

To enable Qdrant in the future:

```bash
# Start Qdrant via Docker
docker compose up qdrant -d

# Ingest the card corpus
.venv/bin/python tools/ingest_qdrant.py
```

Default URL: `http://localhost:6333`

---

## Service Dependency Order

```
Ollama  ←  FastAPI Backend  ←  Vite Frontend
             ↓
         SQLite DBs (embedded)
```

- The frontend only needs the backend.
- The backend calls Ollama for LLM responses but **works without it** (falls back to card-data-grounded deterministic responses).
- SQLite databases are always available as flat files.

---

## Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

| Variable | Default | Description |
|---|---|---|
| `GROQ_API_KEY` | — | **Groq API key (recommended)**. Get free at console.groq.com |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq model to use |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL (local fallback) |
| `OLLAMA_MODEL` | `llama3.2` | Ollama model (local fallback) |
| `UVS_TOKEN` | — | UVS API auth token (for event scraping) |
| `UVS_EMAIL` | — | UVS account email |
| `UVS_GAME_ID` | `3` | Riftbound game ID on UVS platform |
| `UVS_API_BASE` | `https://api.riftbound.uvsgames.com/api/v2` | UVS API base URL |
