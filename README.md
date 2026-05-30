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
