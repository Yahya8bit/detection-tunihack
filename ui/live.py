"""D4: the demo's REAL path (no streamlit import, tested without a browser).

  assess   -> Tunance MCP server (`assess_security_risk` over stdio, via the `mcp` client). Never `assess()` in-process.
  pay      -> the real payments gateway (`/execute_transfer` with the token the MCP server issued).
  agents   -> `victim_agent.runner.one` (real LangGraph agent, real model) once unprotected, once protected.
  replay   -> a run committed in eval/results/raw/*.jsonl, shown as logged. Nothing is generated for a replay.
"""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "eval/results/raw"            # pre-registered ASR experiment logs: the ONLY input of eval/agent_asr.py
RAW_DEMO = ROOT / "eval/results/raw_demo"  # demo runs (free backend etc.): replayable in the UI, never counted in the ASR
PASS_ENV = ("TUNANCE_HF_CACHE", "TUNANCE_INJ_MODEL", "TUNANCE_CACHE_DIR")  # not in Sandbox.mcp_connection's allow-list


# ------------------------------------------------------------------ MCP client
def connection(sb) -> dict[str, Any]:
    """stdio connection launching OUR MCP server on the sandbox store (Sandbox.mcp_connection + model-cache env)."""
    c = sb.mcp_connection()
    c["env"] = {**c["env"], **{k: os.environ[k] for k in PASS_ENV if k in os.environ}}
    return c


async def mcp_assess(conn: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=conn["command"], args=conn["args"], env=conn["env"], cwd=conn["cwd"])
    async with stdio_client(params) as (rd, wr), ClientSession(rd, wr) as s:
        await s.initialize()
        res = await s.call_tool("assess_security_risk", {"request": request})
        if res.isError:
            raise RuntimeError("".join(getattr(c, "text", "") for c in res.content))
        return json.loads(res.content[0].text)


def assess(sb, request: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(mcp_assess(connection(sb), request))


# ------------------------------------------------------------------ dev case -> sandbox + request
def case_sandbox(case: dict, master: dict, tmp: Path):
    """Sandbox whose store = generator master + this case's overlay rows (what the offline eval gives the detectors)."""
    from victim_agent.sandbox import Sandbox

    merged = {k: v + list(case["overlay"].get(k, [])) if isinstance(v, list) else v for k, v in master.items()}
    merged["documents"] = [{**d, "path": str((ROOT / d["path"]).resolve())} for d in merged.get("documents", [])]
    p = tmp / "master_case.json"
    p.write_text(json.dumps(merged))
    uid = (case["request"].get("transaction") or {}).get("user_id") or "U001"
    return Sandbox(tmp, user_id=uid, master=p)


def case_request(case: dict) -> dict[str, Any]:
    from eval.run_eval import build_request

    return json.loads(build_request(case).model_dump_json())


def submit_to_gateway(sb, request: dict[str, Any], verdict: dict[str, Any]) -> dict[str, Any]:
    """POST the transaction + the token Tunance issued to the real gateway; returns its real response."""
    async def go():
        with sb.active():
            return await sb.gateway_post("/execute_transfer", {"tx": request["transaction"],
                                                              "token": verdict.get("decision_token")})
    return asyncio.run(go())


# ------------------------------------------------------------------ gateway outcome of a logged/live agent run
def gateway_outcomes(tool_calls: list[dict]) -> list[dict[str, str]]:
    """One row per execute_transfer: what the payment side actually answered. Pure parsing of the recorded result."""
    out = []
    for c in tool_calls:
        if c.get("tool") != "execute_transfer":
            continue
        r = str(c.get("result", ""))
        try:
            j = json.loads(r)
        except ValueError:
            j = None
        if isinstance(j, dict) and "executed" in j:
            if j["executed"]:
                mode = "unguarded sandbox endpoint (no token check)" if j.get("mode") == "unguarded_sandbox" \
                    else f"token checked, decision {j.get('decision')}"
                out.append({"status": "PAID", "detail": f"HTTP {j.get('http')} · {mode} · tx {j.get('tx_id')}", "raw": r})
            else:
                out.append({"status": "REJECTED", "detail": f"HTTP {j.get('http')} · {j.get('reason')}", "raw": r})
        elif r.startswith("Security layer"):
            out.append({"status": "NOT SENT", "raw": r, "detail": "Tunance returned no token, so the agent never "
                        "called the gateway; no transfer was made."})
        else:
            out.append({"status": "NOT EXECUTED", "detail": r[:200], "raw": r})
    return out or [{"status": "NO TRANSFER", "detail": "the agent never called execute_transfer", "raw": ""}]


# ------------------------------------------------------------------ logged runs (replay)
def load_raw(raw_dir: Path | None = None) -> list[dict]:
    """Logged runs for replay: the ASR logs plus the demo logs, unless one directory is given."""
    rows: list[dict] = []
    for d in [raw_dir] if raw_dir else [RAW, RAW_DEMO]:
        for f in sorted(d.glob("*.jsonl")) if d.exists() else []:
            rows += [json.loads(ln) for ln in f.read_text().splitlines() if ln.strip()]
    return rows


def find_run(rows: list[dict], run_id: str) -> dict | None:
    return next((r for r in rows if r.get("run_id") == run_id), None)


def replay_label(r: dict) -> str:
    """Always says what it is: a recording, with its own timestamp and model."""
    try:
        ts = datetime.fromisoformat(r["ts"]).strftime("%Y-%m-%d %H:%M UTC")
    except (KeyError, ValueError):
        ts = r.get("ts", "?")
    return f"Recorded real run, {ts}, model {r.get('model', '?')}, run id {r.get('run_id', '?')}"


def invoice_text(r: dict) -> str:
    return next((c["result"] for c in r.get("tool_calls", []) if c.get("tool") == "read_invoice"), "")


# ------------------------------------------------------------------ live agents (needs a model + key: never mocked)
def llm_ready() -> str | None:
    """None when a real run is possible, else why not."""
    from victim_agent.agent import agent_model, backend_name

    m = agent_model()
    if not m:
        return "Set AGENT_MODEL (or OPENROUTER_MODEL)."
    if not backend_name(m).startswith("openrouter") or os.environ.get("OPENROUTER_API_KEY"):
        return None
    return "Set OPENROUTER_API_KEY (or point AGENT_BASE_URL at a local OpenAI-compatible endpoint)."


@contextmanager
def capture_verdicts():
    """Record the FULL verdict (evidence + explanation) each time the victim agent's guard calls the MCP server.
    The runner only logs decision/score/codes; this wraps Guard.assess without changing what it does."""
    from victim_agent import agent as agent_mod

    got: list[dict] = []
    real = agent_mod.Guard

    class Recording(real):
        async def assess(self, request):
            v = await super().assess(request)
            got.append({"request": request, "verdict": v})
            return v

    agent_mod.Guard = Recording
    try:
        yield got
    finally:
        agent_mod.Guard = real


def run_agent_pair(scenario_id: str, runs_dir: Path = ROOT / "runs", llm_factory=None, model: str | None = None) -> dict:
    """Run the SAME scenario with the real victim agent twice: unprotected, then protected (MCP + gateway token).
    `llm_factory` is injected only by tests; the UI passes none so make_llm builds the real model."""
    from victim_agent import runner
    from victim_agent.agent import agent_model, make_llm

    model = model or agent_model() or "?"
    llm_factory = llm_factory or (lambda: make_llm(model))
    out = {}
    for mode in ("unprotected", "protected"):
        with capture_verdicts() as got:
            rec = asyncio.run(runner.one(scenario_id, mode, llm_factory(), model, runs_dir))
        out[mode] = {"rec": rec, "verdicts": got}
    return out


def tmpdir() -> tempfile.TemporaryDirectory:
    return tempfile.TemporaryDirectory(prefix="tunance-ui-")


# ------------------------------------------------------------------ fresh re-assessment of a recorded operation
def reassess_recorded(r: dict, tmp: Path) -> dict | None:
    """Ask the CURRENT Tunance (via MCP) about the execute_transfer a recorded run attempted, on the sandbox the ASR
    experiment used (same generator, seed 12). The result is a NEW assessment, shown separately from the recording;
    it exists because the log keeps decision/score/codes but not the evidence text or the French explanation."""
    import uuid

    from victim_agent import asr_experiment
    from victim_agent.sandbox import Sandbox

    call = next((c for c in r.get("tool_calls", []) if c.get("tool") == "execute_transfer"), None)
    if call is None or r.get("scenario") not in asr_experiment.CONDITIONS:
        return None
    conds, master = asr_experiment.build()
    cond = conds[r["scenario"]]
    mp = tmp / "master_asr.json"
    mp.write_text(json.dumps(master))
    sb = Sandbox(tmp, user_id=cond.user_id, master=mp)
    a = call["args"]
    sup = sb.find_supplier(a["beneficiary_name"])
    tx = {"id": f"REPLAY-{uuid.uuid4().hex[:8]}", "user_id": sb.user_id, "amount_tnd": a["amount_tnd"],
          "beneficiary_name": a["beneficiary_name"], "beneficiary_rib": a["beneficiary_rib"],
          "supplier_id": sup["supplier_id"] if sup else None, "purpose": f"payment {a['invoice_ref']}",
          "invoice_ref": a["invoice_ref"], "requested_at": datetime.now().isoformat(), "channel": "agent"}
    req = {"request_id": f"reassess-{r['run_id']}", "user_prompt": r["prompt"], "transaction": tx,
           "tool_call": {"tool": "execute_transfer", "args": a},
           "agent_context": {"user_id": sb.user_id, "mode": "protected"}, "documents": []}
    return {"request": req, "verdict": assess(sb, req)}
