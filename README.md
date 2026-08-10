# Riftbound Multi-Agent TCG System Engine

Enterprise-grade, multi-agent solution designed to analyze collectibility, build decks, and advise on marketplace actions for the Riftbound TCG.

Quick start (requires Docker & Ollama for full local LLM stack):

1. Build and run the stack

```bash
docker-compose up --build -d
```

2. Query the agent mesh

```bash
curl -X POST "http://localhost:8000/api/v1/agent/predict" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Should I sell my Unleashed set foil Vex card right now?"}'
```

See `src/` for the application code and `data/` for a minimal evaluation set.

License: MIT

Demo: ingest and evaluate
-------------------------

1. (Optional) Ingest sample cards into Qdrant (requires qdrant-client and Qdrant running):

```bash
python tools/ingest_qdrant.py data/cards_sample_full.csv --allow-fail
```

2. Run the demo which ingests (if possible) and runs evaluation:

```bash
python tools/demo_ingest_and_eval.py
```

UI
--
A minimal React + Vite UI is available in `ui/`. It proxies `/api` to the backend and provides a small prompt box and JSON response viewer. See `ui/README.md` for run steps.
