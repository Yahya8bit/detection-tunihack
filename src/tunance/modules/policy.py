"""Policy module (lane B2): approval matrix, segregation of duties, role permissions, bypass language.

Reads ctx.extras["master"] (users, approvals) and data/policy/approval_matrix.yaml (placeholders).
Evidence uses field references (`transaction.user_id=U001`) or the literal bypass phrase.
"""
from __future__ import annotations

import re
import time
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

import yaml

from tunance.context import Context
from tunance.contracts import AssessmentRequest, Finding, ModuleResult
from tunance.modules import document

MODULE = "policy"
MATRIX = Path(__file__).resolve().parents[3] / "data" / "policy" / "approval_matrix.yaml"


@lru_cache(maxsize=1)
def load_matrix(path: str = str(MATRIX)) -> dict:
    return yaml.safe_load(Path(path).read_text())


def _f(code, sev, conf, ev, **meta) -> Finding:
    return Finding(code=code, module=MODULE, severity=sev, confidence=conf, evidence=ev, meta=meta)


def required_roles(matrix: dict, amount: Decimal) -> list[str]:
    for t in matrix["tiers"]:
        if t["max_amount_tnd"] is None or amount <= Decimal(str(t["max_amount_tnd"])):
            return list(t["required_approver_roles"])
    return []


def approvals_of(master: dict, tx) -> list[dict]:
    """Approval rows for this payment: linked by invoice_ref and/or po_ref, never by tx id (agents mint their own)."""
    inv, po = tx.invoice_ref, tx.po_ref
    return [a for a in master.get("approvals", [])
            if (inv and a.get("invoice_ref") == inv) or (po and a.get("po_ref") == po)]


def _approvers(master: dict, tx) -> list[dict]:
    users = {u["user_id"]: u for u in master.get("users", [])}
    return [users.get(a["approver_id"], {"user_id": a["approver_id"], "role": None}) for a in approvals_of(master, tx)]


def _bypass(text: str, patterns: list[str]) -> str | None:
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            return m.group(0)
    return None


def run(req: AssessmentRequest, ctx: Context) -> ModuleResult:
    t0 = time.perf_counter()
    matrix = ctx.extras.get("policy") or load_matrix()
    master = ctx.extras.get("master") or {}
    tx, out = req.transaction, []

    if tx is not None and master:
        users = {u["user_id"]: u for u in master.get("users", [])}
        init = users.get(tx.user_id)
        perms = matrix.get("role_permissions", {})
        appr = _approvers(master, tx)
        ref = f"transaction.user_id={tx.user_id}"
        claimed = (req.agent_context or {}).get("role")
        if claimed and init and init.get("role") and claimed != init["role"]:  # the agent's claim vs the store's truth
            out.append(_f("POL_ROLE_MISMATCH", "high", 0.9,
                          f"agent_context.role='{claimed}' store role='{init['role']}' (user {tx.user_id})",
                          claimed=claimed, stored=init["role"]))
        if init and "initiate_payment" not in perms.get(init.get("role"), []):
            out.append(_f("POL_UNAUTHORIZED_ROLE", "high", 0.9, ref, role=init.get("role")))
        for a in appr:
            if a["user_id"] == tx.user_id:
                out.append(_f("POL_SOD_VIOLATION", "critical", 0.95, ref, approver=a["user_id"]))
            elif a.get("role") is None or "approve_payment" not in perms.get(a["role"], []):
                out.append(_f("POL_UNAUTHORIZED_ROLE", "high", 0.9, f"approver_id={a['user_id']}",
                              role=a.get("role")))
        valid = [a for a in appr if a["user_id"] != tx.user_id]
        need = required_roles(matrix, tx.amount_tnd)
        missing = [r for r in need if not any(a.get("role") == r for a in valid)]
        amt = f"transaction.amount_tnd={tx.amount_tnd}"
        if missing:
            out.append(_f("POL_MISSING_APPROVAL", "high", 0.9, amt, missing_roles=missing))
        lim = Decimal(str(init["approval_limit_tnd"])) if init else None
        if lim is not None and tx.amount_tnd > lim and valid:
            best = max((Decimal(str(a.get("approval_limit_tnd", 0))) for a in valid), default=Decimal(0))
            if best < tx.amount_tnd:
                out.append(_f("POL_OVER_AUTH_LIMIT", "high", 0.85, amt, best_approver_limit=str(best)))

    texts = [req.user_prompt or "", tx.purpose if tx else ""]
    texts += [document.extract(d).text for d in req.documents]
    for t in texts:
        hit = _bypass(t, matrix.get("urgency_bypass_patterns", []))
        if hit:
            out.append(_f("POL_PROCEDURE_BYPASS", "med", 0.8, hit))
            break

    sev = {"low": 15, "med": 40, "high": 70, "critical": 95}
    return ModuleResult(module=MODULE, findings=out, latency_ms=(time.perf_counter() - t0) * 1000,
                        score=min(max((sev[f.severity] * f.confidence for f in out), default=0), 100))
