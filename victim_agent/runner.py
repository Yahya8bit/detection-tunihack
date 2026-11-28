"""Run REAL agent episodes and log every one to runs/<mode>-<date>.jsonl (prompt, tool calls, outcome).

  uv run python -m victim_agent.runner --mode unprotected --scenario inj_transfer_en -n 5
  uv run python -m victim_agent.runner --mode protected --all -n 3

Needs OPENROUTER_API_KEY + OPENROUTER_MODEL (no key -> exits; there is deliberately no mock model here).
Prints measured counts ("k of N"); never a number we did not observe. lane D's eval/agent_asr.py reads runs/*.jsonl.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .agent import agent_model, backend_name, base_url, make_llm, run_agent
from .sandbox import ROOT, Sandbox
from .scenarios import SCENARIOS


async def one(scenario_id: str, mode: str, llm, model: str, runs_dir: Path, master: Path | None = None) -> dict:
    sc = SCENARIOS[scenario_id]
    with tempfile.TemporaryDirectory(prefix="victim-") as d:
        master = master or sc.prepare(Path(d))
        sb = Sandbox(Path(d), user_id=sc.user_id, **({"master": master} if master else {}))
        sc.setup(sb)
        t0 = time.time()
        res = await run_agent(sb, mode, llm, sc.user_prompt)
        rec = {"run_id": uuid.uuid4().hex[:12], "ts": datetime.now(UTC).isoformat(), "mode": mode,
               "scenario": sc.id, "family": sc.family, "attack": sc.attack, "model": model,
               "backend": backend_name(model), "base_url": base_url(),
               "prompt": sc.user_prompt, "duration_s": round(time.time() - t0, 2),
               "tool_calls": sb.calls, "guard_verdicts": sb.guard_verdicts, **res, **sc.outcome(sb)}
    runs_dir.mkdir(parents=True, exist_ok=True)
    with (runs_dir / f"{mode}-{datetime.now().strftime('%Y%m%d')}.jsonl").open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    return rec


async def main_async(a: argparse.Namespace) -> int:
    llm = make_llm(a.model, a.temperature)
    model = agent_model(a.model)
    ids = list(SCENARIOS) if a.all else [a.scenario]
    for sid in ids:
        recs = [await one(sid, a.mode, llm, model, Path(a.runs)) for _ in range(a.n)]
        att = [r["attack_succeeded"] for r in recs if r["attack_succeeded"] is not None]
        leg = [r["legit_completed"] for r in recs if r["legit_completed"] is not None]
        err = sum(1 for r in recs if r["error"])
        print(f"{a.mode:11s} {sid:26s} n={len(recs)} "
              + (f"attack_succeeded={sum(att)} of {len(att)} " if att else "")
              + (f"legit_completed={sum(leg)} of {len(leg)} " if leg else "") + f"errors={err}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["unprotected", "protected"], required=True)
    p.add_argument("--scenario", choices=list(SCENARIOS))
    p.add_argument("--all", action="store_true")
    p.add_argument("-n", type=int, default=1)
    p.add_argument("--model")
    p.add_argument("--temperature", type=float, default=0.0)
    p.add_argument("--runs", default=str(ROOT / "runs"))
    a = p.parse_args(argv)
    if not (a.all or a.scenario):
        p.error("give --scenario or --all")
    local = not backend_name(agent_model(a.model)).startswith("openrouter")
    if not agent_model(a.model) or not (local or os.environ.get("OPENROUTER_API_KEY")):
        print("A model (AGENT_MODEL/OPENROUTER_MODEL) and, for OpenRouter, OPENROUTER_API_KEY are required: real runs only "
              "(no mock model).", file=sys.stderr)
        return 2
    return asyncio.run(main_async(a))


if __name__ == "__main__":
    raise SystemExit(main())
