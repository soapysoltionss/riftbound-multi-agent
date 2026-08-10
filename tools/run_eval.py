"""
Lean evaluation runner — minimises Groq token usage.

Phase 1 (FREE — no LLM):
  - Run _simple_route() on all 33 prompts.
  - Score routing accuracy vs expected_primary_intent.

Phase 2 (CHEAP — 1 LLM call per category, 5 calls total):
  - Pick the first prompt from each unique expected_primary_intent.
  - Call the full run_agent_mesh() pipeline.
  - Print a brief quality snapshot.

Usage:
  cd riftbound-multi-agent
  .venv/bin/python tools/run_eval.py
"""

import csv
import json
import os
import sys
import textwrap
from pathlib import Path

# Make sure src/ is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agents.orchestrator import _simple_route, run_agent_mesh

# ── helpers ──────────────────────────────────────────────────────────────────

def normalise(intent: str) -> str:
    """Collapse DECK_MATH into DECK_BUILDING for routing comparison
    (the router doesn't have a DECK_MATH bucket — it routes to DECK_BUILDING)."""
    return "DECK_BUILDING" if intent == "DECK_MATH" else intent


def short(text, width=120):
    if isinstance(text, dict):
        text = json.dumps(text, indent=2)
    lines = str(text).splitlines()
    snippet = "\n".join(lines[:6])
    return textwrap.shorten(snippet, width=width, placeholder=" …")


# ── load eval set ─────────────────────────────────────────────────────────────

CSV_PATH = Path(__file__).parent.parent / "data" / "evaluation_set.csv"
rows = []
with open(CSV_PATH, newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        rows.append(r)

print(f"\n{'='*70}")
print(f"  RIFTBOUND EVAL — {len(rows)} prompts")
print(f"{'='*70}\n")

# ── Phase 1: routing accuracy (zero tokens) ───────────────────────────────────

print("PHASE 1 — Routing accuracy (no LLM calls)\n")

correct = 0
wrong_rows = []

for i, row in enumerate(rows, 1):
    prompt   = row["prompt"]
    expected = normalise(row["expected_primary_intent"])
    routing  = _simple_route(prompt)
    actual   = routing["primary_intent"]

    ok = actual == expected
    if ok:
        correct += 1
        mark = "✓"
    else:
        wrong_rows.append((i, prompt[:60], expected, actual))
        mark = "✗"

    print(f"  [{mark}] #{i:02d}  expected={expected:<18} got={actual:<18}  {prompt[:55]}")

pct = correct / len(rows) * 100
print(f"\n  Routing accuracy: {correct}/{len(rows)}  ({pct:.1f}%)\n")

if wrong_rows:
    print("  ── Mismatches ──")
    for num, p, exp, got in wrong_rows:
        print(f"    #{num:02d}  expected {exp}  got {got}  | {p}")
    print()

# ── Phase 2: one LLM call per category (≤5 calls) ────────────────────────────

print("PHASE 2 — Answer quality (1 call per category, ≤5 Groq calls)\n")

seen_intents = set()
sample_rows  = []
for row in rows:
    intent = row["expected_primary_intent"]
    if intent not in seen_intents:
        seen_intents.add(intent)
        sample_rows.append(row)

for row in sample_rows:
    prompt   = row["prompt"]
    expected = row["expected_primary_intent"]
    notes    = row.get("notes", "")

    print(f"  ── {expected} ──")
    print(f"  Q: {prompt}")
    print(f"  Expected: {notes[:100]}")

    try:
        result = run_agent_mesh(prompt)
        routing_intent = result["routing"]["primary_intent"]
        agents = result.get("agent_responses", {})
        first_key = next(iter(agents), None)
        answer = agents[first_key] if first_key else result

        print(f"  Routed to: {routing_intent}")
        print(f"  Answer preview: {short(answer)}")
    except Exception as e:
        print(f"  ERROR: {e}")

    print()

print("Done.")
