"""
Lean evaluation runner — saves Groq tokens.

Phase 1 (all 33 rows): routing accuracy — zero LLM calls.
Phase 2 (5 rows):      one real agent call per intent category.

Results printed to stdout and saved to data/eval_results_lean.csv
"""
import csv
import json
import sys
import os
import time

# ── path setup ──────────────────────────────────────────────────────────────
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Load .env so GROQ_API_KEY is available to llm_client
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, ".env"))
except ImportError:
    pass

from src.agents.orchestrator import _simple_route, run_agent_mesh  # noqa: E402

EVAL_CSV   = os.path.join(ROOT, "data", "evaluation_set.csv")
OUTPUT_CSV = os.path.join(ROOT, "data", "eval_results_lean.csv")

# ── helpers ──────────────────────────────────────────────────────────────────
def route_only(prompt: str) -> str:
    """Return primary_intent without calling any LLM."""
    result = _simple_route(prompt)
    return result.get("primary_intent", "UNKNOWN")


# ── Phase 1: routing accuracy ─────────────────────────────────────────────
def phase1(rows):
    print("\n" + "="*70)
    print("PHASE 1 — ROUTING ACCURACY (0 LLM calls)")
    print("="*70)
    correct = 0
    results = []
    for i, row in enumerate(rows, 1):
        prompt   = row["prompt"]
        expected = row["expected_primary_intent"].strip()
        got      = route_only(prompt)
        ok       = "✅" if got == expected else "❌"
        if got == expected:
            correct += 1
        results.append({**row, "routed_to": got, "routing_ok": got == expected})
        print(f"{ok} [{i:02d}] {expected:20s} → got {got:20s} | {prompt[:60]}")

    pct = correct / len(rows) * 100
    print(f"\nRouting accuracy: {correct}/{len(rows)} = {pct:.1f}%")
    return results, pct


# ── Phase 2: one live agent call per category ─────────────────────────────
CATEGORY_SAMPLES = {
    "DECK_BUILDING":  "Give me a competitive deck list for Irelia in Unleashed.",
    "COLLECTIBILITY": "Should I hold or sell my foil Draven?",
    "MARKET_ECONOMY": "What is the price trend for top Spiritforged legends?",
    "GENERAL":        "What sets are currently in the Riftbound metagame?",
    "DECK_MATH":      "If my deck is 40 cards and I run 3 copies of a key combo piece, what is the probability of drawing it in my opening 5-card hand?",
}

def phase2():
    print("\n" + "="*70)
    print("PHASE 2 — LIVE AGENT CALLS (1 per category = 5 Groq calls max)")
    print("="*70)
    live_results = {}
    for intent, prompt in CATEGORY_SAMPLES.items():
        print(f"\n▶ {intent}")
        print(f"  Prompt: {prompt[:80]}")
        t0 = time.time()
        try:
            resp = run_agent_mesh(prompt)
            elapsed = time.time() - t0
            agent_out = resp.get("agent_responses", {})
            first_val = next(iter(agent_out.values()), {}) if agent_out else {}
            if isinstance(first_val, dict):
                for k, v in first_val.items():
                    snippet = str(v)[:200]
                    print(f"  [{k}] {snippet}")
            else:
                print(f"  {str(first_val)[:300]}")
            live_results[intent] = {
                "ok": True,
                "elapsed": round(elapsed, 1),
                "response": first_val,
                "answer_summary": str(first_val)[:500],
                "answer_full": json.dumps(first_val, default=str),
            }
            print(f"  ⏱  {elapsed:.1f}s")
        except Exception as e:
            elapsed = time.time() - t0
            print(f"  ❌ ERROR after {elapsed:.1f}s: {e}")
            live_results[intent] = {
                "ok": False,
                "elapsed": round(elapsed, 1),
                "error": str(e),
                "answer_summary": f"ERROR: {e}",
                "answer_full": json.dumps({"error": str(e)}),
            }
        time.sleep(15)   # stay well within Groq rate limits (free tier ~4 req/min)
    return live_results


ANSWERS_CSV = os.path.join(ROOT, "data", "eval_answers_lean.csv")

# ── Save CSV ──────────────────────────────────────────────────────────────
def save_csv(phase1_rows, live_results):
    # Routing results — all 33 rows
    fieldnames = list(phase1_rows[0].keys())
    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(phase1_rows)
    print(f"\n📄 Routing results saved  → {OUTPUT_CSV}")

    # Live agent answers — 5 rows, full JSON response preserved
    answer_rows = []
    for intent, prompt in CATEGORY_SAMPLES.items():
        r = live_results.get(intent, {})
        answer_rows.append({
            "intent":       intent,
            "prompt":       prompt,
            "ok":           r.get("ok", False),
            "elapsed_s":    r.get("elapsed", ""),
            "answer_full":  r.get("answer_full", r.get("error", "")),
        })
    with open(ANSWERS_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["intent", "prompt", "ok", "elapsed_s", "answer_full"])
        writer.writeheader()
        writer.writerows(answer_rows)
    print(f"📄 Agent answers saved     → {ANSWERS_CSV}")


# ── main ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    with open(EVAL_CSV, newline="") as f:
        rows = list(csv.DictReader(f))

    p1_rows, accuracy = phase1(rows)
    live = phase2()
    save_csv(p1_rows, live)

    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    print(f"  Routing accuracy : {accuracy:.1f}%")
    print(f"  Live agent calls : {len(live)}")
    ok_count = sum(1 for v in live.values() if v.get("ok"))
    print(f"  Agent successes  : {ok_count}/{len(live)}")
    for intent, r in live.items():
        status = "✅" if r.get("ok") else "❌"
        print(f"  {status} {intent:20s}  {r.get('elapsed', '?')}s")
