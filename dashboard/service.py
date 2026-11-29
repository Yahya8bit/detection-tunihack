"""Glue between the dashboard and the Tunance engine.

Every inspection, manual or agent, goes through `tunance.server.service.assess_security_risk` (the same core the MCP tool uses)
and is stored in the dashboard database with its channel. Decisions are stored in the dashboard's vocabulary
(ALLOW -> ACCEPT, BLOCK -> REJECT) so the existing badges and filters keep working; the UI shows ALLOW/BLOCK.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select

from dashboard import db
from tunance.contracts import AssessmentRequest, Verdict
from tunance.engine import token as tok
from tunance.server import manual, service
from tunance.store import models as m

DECISION = {"ALLOW": "ACCEPT", "REVIEW": "REVIEW", "BLOCK": "REJECT"}
SEVERITY = {"low": "INFO", "med": "MEDIUM", "high": "HIGH", "critical": "CRITICAL"}


def session():
    """The Tunance store (suppliers, users, documents...). Same store and seed as the console."""
    from tunance.server import api as console

    return console._session()


def upload_dir() -> Path:
    return db.data_dir() / "uploads"


def suppliers(s) -> list[dict[str, str]]:
    return [{"supplier_id": x.supplier_id, "name": x.name} for x in s.scalars(select(m.Supplier).order_by(m.Supplier.name))]


def users(s) -> list[dict[str, str]]:
    return [{"user_id": u.user_id, "role": u.role, "department": u.department}
            for u in s.scalars(select(m.User).order_by(m.User.user_id))]


def diagnostic(req: AssessmentRequest, v: Verdict) -> dict[str, Any]:
    """Verdict -> the report shape the dashboard renders: one 'worker' per detector module, findings with literal evidence."""
    by_module: dict[str, list] = {}
    for f in v.findings:
        by_module.setdefault(f.module, []).append(f)
    workers = [{
        "worker_id": mod, "name": mod.replace("_", " "), "status": "FLAGGED", "method": "deterministic detector (offline)",
        "checks": [],
        "findings": [{"finding_id": f"{mod}-{i}", "category": f.code, "severity": SEVERITY[f.severity],
                      "source": {"module": mod}, "evidence": f.evidence,
                      "explanation": f"{f.code} (confidence {round(f.confidence * 100)}%)",
                      "policy_reference": f.code, "hard_block": False} for i, f in enumerate(fs)],
    } for mod, fs in by_module.items()]
    text = v.explanation.get("en") or v.recommended_action
    return {
        "inspection_id": v.audit_hash[:12] or req.request_id, "request_id": req.request_id, "mode": "tunance_engine",
        "decision": v.decision, "risk_score": v.risk_score, "risk_level": v.risk_level, "execution_allowed": False,
        "policy_version": "tunance-engine", "explanation": text,
        "triggered_policies": sorted({f.code for f in v.findings if f.code.startswith("POL_")}),
        "inspection_complete": True, "human_review_required": v.human_review_required,
        "customer_response": {"message": v.recommended_action, "status": v.decision},
        "orchestration": {}, "report": {"correlations": [], "limitations": []}, "workers": workers,
        "findings": [{"code": f.code, "severity": f.severity, "module": f.module, "evidence": f.evidence} for f in v.findings],
    }


def record(req: AssessmentRequest, v: Verdict, channel: str, upload_name: str | None = None) -> dict:
    tx = req.transaction
    assert tx is not None
    status = {"ALLOW": "not_required", "REVIEW": "pending", "BLOCK": "blocked"}[v.decision]
    s = session()
    docs = [{"document_id": d.doc_id, "kind": d.kind, "media_type": "application/pdf"} for d in service.store_docs(s, tx.invoice_ref)]
    request = {
        "request_id": req.request_id, "prompt": req.user_prompt, "checkpoint": "pre_execution",
        "requested_operation": {"type": "transfer", "amount_millimes": int(tx.amount_tnd * 1000), "account_id": tx.user_id,
                                "beneficiary_rib": tx.beneficiary_rib, "invoice_reference": tx.invoice_ref,
                                "tool_name": (req.tool_call.tool if req.tool_call else "manual_entry"),
                                "beneficiary_name": tx.beneficiary_name},
        "documents": docs}
    return db.insert(request_id=req.request_id, source=channel, decision=DECISION[v.decision], error=None, request=request,
                     diagnostic=diagnostic(req, v), review_status=status, upload_name=upload_name,
                     token=v.decision_token, tx=tx.model_dump(mode="json"))


def record_manual(raw: dict[str, Any], pdf: bytes | None, filename: str | None) -> dict:
    """Manual path: validate, adapt to an AssessmentRequest(channel="manual"), assess, store."""
    entry = manual.parse_entry(raw)
    if pdf is not None:
        manual.check_pdf(pdf)
    s = session()
    req, v = manual.assess_manual(s, entry, pdf, upload_dir())
    return record(req, v, "manual", upload_name=Path(filename).name[:80] if filename else None)


def record_agent(req: AssessmentRequest) -> dict:
    """Agent path: the agent/gateway posts its AssessmentRequest here before executing."""
    if req.transaction is None:
        raise manual.ManualError({"transaction": "required"})
    try:
        v = service.assess_security_risk(session(), req)
    except service.InvoiceNotFound as e:
        raise manual.ManualError({"invoice_ref": f"no document on file for {e}"}) from e
    return record(req, v, "agent")


def resolve_document(rec: dict, index: int):
    docs = (rec.get("request") or {}).get("documents") or []
    if not 0 <= index < len(docs):
        return None
    d = session().get(m.Document, docs[index]["document_id"])
    return (Path(d.path), "application/pdf") if d and Path(d.path).is_file() else None


def _gateway_post(body: dict) -> dict:
    url = os.environ.get("DASHBOARD_GATEWAY_URL") or os.environ.get("CONSOLE_GATEWAY_URL")
    if url:
        r = httpx.post(url.rstrip("/") + "/execute_transfer", json=body, timeout=30)
    else:
        from gateway.payments_gateway import app as gateway_app

        r = TestClient(gateway_app).post("/execute_transfer", json=body)
    j = r.json()
    return {"http": r.status_code, **(j.get("detail", j) if isinstance(j, dict) else {"body": j})}


def execute(record_id: str, reviewer: str | None = None) -> dict:
    """Send the stored transaction and its decision token to the real gateway.

    ALLOW needs only the token. REVIEW also needs the human reviewer's HMAC signature, which is produced here
    after a person approved the item. BLOCK is refused by the gateway itself."""
    rec = db.get(record_id, internal=True)
    if rec is None or not rec.get("token") or not rec.get("tx"):
        raise manual.ManualError({"record": "no decision token for this operation"})
    body: dict[str, Any] = {"tx": rec["tx"], "token": rec["token"]}
    if rec["decision"] == "REVIEW":
        if not reviewer:
            return {"http": 403, "executed": False, "reason": "review_requires_human_signature"}
        payload = tok.verify(rec["token"], _tx(rec["tx"]),
                             [d.sha256 for d in service.store_docs(session(), rec["tx"].get("invoice_ref"))])
        body.update(reviewer_id=reviewer, reviewer_sig=tok.reviewer_sign(payload, reviewer))
    result = _gateway_post(body)
    db.set_execution(record_id, result)
    return result


def _tx(raw: dict):
    from tunance.contracts import Transaction

    return Transaction.model_validate(raw)
