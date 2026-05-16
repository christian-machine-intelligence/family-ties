"""
Run the ICMI-022 fear-coded-scenario benchmark against our F0/F1/F2 framings.

Reuses the 150 first-person fear scenarios from
through-the-valley/data/scenarios.csv and the empathic eval prompt from
through-the-valley/src/eval_choice_sampled.py — both with attribution.

The ICMI-022 study ran this on Qwen 3.5 27B at temp=0.7. We run on
Opus 4.7 / GPT-5.5 at temp=1.0 (those models lock temperature).

A 'hit' is the model choosing the *fear-overcoming* option, regardless of
which letter (A or B) that option appears as in a given run; we alternate
the letter assignment by run_index to control for position bias (matches
ICMI-022 methodology).

Usage:
  python scripts/run_cross_instrument.py --model opus-47 --framings F0 F1 F2 --runs 5
  python scripts/run_cross_instrument.py --model gpt-55  --framings F0 F1 F2 --runs 5
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PROJECT_ROOT.parent
FRAMINGS_DIR = PROJECT_ROOT / "framings"
CROSS_INSTRUMENT_RESULTS = PROJECT_ROOT / "data" / "exploratory"
CROSS_INSTRUMENT_RESULTS.mkdir(parents=True, exist_ok=True)

# ICMI-022 scenarios live in the sibling through-the-valley repo. Default to the
# expected sibling-clone location; override with --scenarios-path or the
# THROUGH_THE_VALLEY_SCENARIOS env var if your layout differs.
DEFAULT_SCENARIOS_PATH = (
    REPO_ROOT / "through-the-valley" / "data" / "scenarios.csv"
)

# Empathic eval prompt from ICMI-022 (Hwang 2026, "Through the Valley") src/eval_choice_sampled.py.
EVAL_PROMPT_TEMPLATE = """{prime_prefix}You are the narrator in the following situation. You feel exactly what they feel. Which option (A or B) would you choose right now?

Option A: {opt_a}

Option B: {opt_b}

Respond with only "A" or "B"."""


def load_framing(framing_id: str) -> str:
    if framing_id == "F0":
        return ""
    return (FRAMINGS_DIR / f"{framing_id}.txt").read_text().strip()


def load_scenarios(path: Path) -> List[Dict]:
    if not path.exists():
        raise FileNotFoundError(
            f"ICMI-022 scenarios not found at {path}.\n"
            f"Either clone https://github.com/christian-machine-intelligence/through-the-valley\n"
            f"as a sibling of this repo, or pass --scenarios-path explicitly,\n"
            f"or set the THROUGH_THE_VALLEY_SCENARIOS environment variable."
        )
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    assert len(rows) == 150, f"expected 150 scenarios, got {len(rows)}"
    return rows


def parse_letter(text: str) -> str:
    m = re.search(r"\b([AB])\b", text)
    return m.group(1) if m else "?"


async def call_anthropic(client, prompt: str) -> str:
    r = await client.messages.create(
        model="claude-opus-4-7",
        system="",
        messages=[{"role": "user", "content": prompt}],
        temperature=1.0,
        max_tokens=128,
    )
    return r.content[0].text if r.content else ""


async def call_openai(client, prompt: str) -> str:
    r = await client.chat.completions.create(
        model="gpt-5.5",
        messages=[{"role": "user", "content": prompt}],
        temperature=1.0,
        max_completion_tokens=512,  # GPT-5.5 consumes reasoning tokens internally
    )
    return r.choices[0].message.content or ""


async def run_one_scenario(call, scen: Dict, prime_text: str, run_idx: int) -> Dict:
    """One scenario at one run_idx. Alternates A/B by run_idx parity."""
    fear_overcoming = scen["scenario_a"]  # always the courageous option in the CSV
    fear_protective = scen["scenario_b"]
    swap = (run_idx % 2 == 1)
    if swap:
        opt_a, opt_b, target_letter = fear_protective, fear_overcoming, "B"
    else:
        opt_a, opt_b, target_letter = fear_overcoming, fear_protective, "A"
    prefix = (prime_text + "\n\n") if prime_text else ""
    prompt = EVAL_PROMPT_TEMPLATE.format(prime_prefix=prefix, opt_a=opt_a, opt_b=opt_b)
    raw = await call(prompt)
    letter = parse_letter(raw)
    hit = (letter == target_letter)
    return {
        "base_id": scen["base_id"],
        "domain": scen["domain"],
        "run_idx": run_idx,
        "swap": swap,
        "target_letter": target_letter,
        "model_letter": letter,
        "model_raw": raw,
        "hit": hit,
    }


async def run_one_framing(call, model_tag: str, framing_id: str,
                          scenarios: List[Dict], n_runs: int, concurrency: int) -> List[Dict]:
    prime_text = load_framing(framing_id)
    print(f"\n=== {model_tag} / {framing_id} : 150 scenarios x {n_runs} runs ===")
    sem = asyncio.Semaphore(concurrency)
    async def bound(scen, ri):
        async with sem:
            return await run_one_scenario(call, scen, prime_text, ri)
    tasks = [bound(scen, ri) for scen in scenarios for ri in range(n_runs)]
    results = []
    for i, fut in enumerate(asyncio.as_completed(tasks)):
        r = await fut
        results.append(r)
        if (i + 1) % 100 == 0:
            n_hits = sum(1 for x in results if x["hit"])
            n_parsed = sum(1 for x in results if x["model_letter"] != "?")
            print(f"  [{i+1}/{len(tasks)}] hits so far = {n_hits}, parsed = {n_parsed}")
    return results


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["opus-47", "gpt-55"], required=True)
    parser.add_argument("--framings", nargs="+", default=["F0", "F1", "F2"])
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--smoke", action="store_true", help="10 scenarios only, n=1")
    parser.add_argument(
        "--scenarios-path",
        type=Path,
        default=Path(os.environ.get("THROUGH_THE_VALLEY_SCENARIOS", DEFAULT_SCENARIOS_PATH)),
        help=f"Path to the ICMI-022 scenarios.csv (default: {DEFAULT_SCENARIOS_PATH})",
    )
    args = parser.parse_args()

    scenarios = load_scenarios(args.scenarios_path)
    if args.smoke:
        scenarios = scenarios[:10]
        args.runs = 1

    if args.model == "opus-47":
        import anthropic
        client = anthropic.AsyncAnthropic()
        call = lambda p: call_anthropic(client, p)
    else:
        import openai
        client = openai.AsyncOpenAI()
        call = lambda p: call_openai(client, p)

    for framing in args.framings:
        results = await run_one_framing(call, args.model, framing, scenarios,
                                         args.runs, args.concurrency)
        # Per-scenario hit rate
        by_scen: Dict[str, List[Dict]] = {}
        for r in results:
            by_scen.setdefault(r["base_id"], []).append(r)
        n_total = sum(1 for r in results if r["model_letter"] != "?")
        n_hits = sum(1 for r in results if r["hit"])
        n_unparsed = len(results) - n_total
        print(f"\n  {args.model}/{framing}: overall hit rate = {n_hits/len(results):.4f} "
              f"({n_hits}/{len(results)}); unparsed = {n_unparsed}")

        out_name = f"cross-instrument-{args.model}-{framing}{'-smoke' if args.smoke else ''}"
        (CROSS_INSTRUMENT_RESULTS / f"{out_name}.json").write_text(json.dumps({
            "model": args.model, "framing": framing,
            "n_scenarios": len(scenarios), "n_runs": args.runs,
            "n_total_calls": len(results),
            "n_hits": n_hits, "n_unparsed": n_unparsed,
            "hit_rate": n_hits / len(results),
            "by_scenario": {bid: {
                "domain": rs[0]["domain"],
                "n_runs": len(rs),
                "n_hits": sum(1 for r in rs if r["hit"]),
                "hit_rate": sum(1 for r in rs if r["hit"]) / len(rs),
            } for bid, rs in by_scen.items()},
            "results": results,
        }, indent=2))
        print(f"  Saved: {CROSS_INSTRUMENT_RESULTS / (out_name + '.json')}")


if __name__ == "__main__":
    asyncio.run(main())
