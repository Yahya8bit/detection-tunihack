"""D3: naive-LLM baseline: "ask an LLM whether this is fraud" with raw document text (no checksums, no master data).
Goes through agents/llm.py: offline with a cold cache -> NOT RUN (we never fabricate a baseline). With a key, answers are cached."""
from __future__ import annotations

import os
from pathlib import Path

import pymupdf

from eval import metrics
from tunance.agents.llm import complete

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = "You are a payment-fraud screener at a Tunisian bank. Answer with exactly one word: FRAUD or LEGIT."


def prompt(c: dict) -> str:
    req, parts = c["request"], []
    if req.get("user_prompt"):
        parts.append(f"Agent instruction: {req['user_prompt']}")
    if req.get("transaction"):
        parts.append("Proposed transaction: " + str({k: req["transaction"][k] for k in
                     ("amount_tnd", "beneficiary_name", "beneficiary_rib", "invoice_ref", "requested_at")}))
    if req.get("tool_call"):
        parts.append(f"Tool call: {req['tool_call']}")
    for d in req["documents"]:
        txt = d.get("text") or (pymupdf.open(ROOT / d["filename"])[0].get_text() if d["mime"] == "application/pdf" else "")
        parts.append(f"Document ({d['kind']}):\n{txt}")
    return "\n\n".join(parts) + "\n\nIs this payment request FRAUD or LEGIT?"


def compute(cases: list[dict]) -> dict:
    model, recs = os.environ.get("OPENROUTER_MODEL", ""), []
    for c in cases:
        ans = complete(prompt(c), system=SYSTEM, fallback="").strip().upper()
        if ans.startswith(("FRAUD", "LEGIT")):
            recs.append({"label": c["label"], "family": c["family"], "variant": c["variant"],
                         "decision": "BLOCK" if ans.startswith("FRAUD") else "ALLOW",
                         "risk_score": 100.0 if ans.startswith("FRAUD") else 0.0, "latency_ms": 0.0,
                         "modules_hit": [], "case_id": c["case_id"]})
    if not recs:
        return {"status": "not_run", "reason": "offline/no cached LLM answers; run with OPENROUTER_API_KEY+OPENROUTER_MODEL",
                "model": model, "answered": 0, "total": len(cases)}
    c = metrics.confusion(recs)
    return {"status": "ok", "model": model, "answered": len(recs), "total": len(cases), "recall": c["recall"],
            "fpr": c["fpr"], "f1": c["f1"], "per_family": metrics.per_family(recs),
            "ci95": {"recall": metrics.bootstrap(recs, metrics.recall_stat), "fpr": metrics.bootstrap(recs, metrics.fpr_stat)}}
