"""Mock core-banking payments gateway. Fails closed.

execute_transfer requires a valid decision token from assess_security_risk:
 - signature, expiry, tx + document hashes must match, nonce unused (replay -> reject)
 - BLOCK is never executed; REVIEW additionally needs a reviewer HMAC signature
 - any internal error => reject (503)
/unguarded/execute_transfer exists ONLY for the sandbox "unprotected agent" baseline and is
disabled unless TUNANCE_SANDBOX_UNGUARDED=1.
"""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError

from tunance.contracts import Transaction
from tunance.engine import token
from tunance.server.service import store_docs
from tunance.store.db import get_engine, get_session
from tunance.store.models import Transfer, UsedNonce

app = FastAPI(title="Payments gateway (mock)")


class TransferIn(BaseModel):
    tx: Transaction
    token: str | None = None
    reviewer_id: str | None = None
    reviewer_sig: str | None = None


def _reject(code: int, reason: str):
    raise HTTPException(code, {"executed": False, "reason": reason})


def execute(req: TransferIn, s=None) -> dict:
    """Core logic (also unit-tested directly). Raises HTTPException on rejection."""
    s = s or get_session(get_engine())
    try:
        docs = [d.sha256 for d in store_docs(s, req.tx.invoice_ref)]
        try:
            payload = token.verify(req.token, req.tx, docs)
        except token.TokenError as e:
            _reject(403, e.reason)
        if payload["d"] == "BLOCK":
            _reject(403, "decision_block")
        if payload["d"] == "REVIEW" and not token.reviewer_verify(
                payload, req.reviewer_id or "", req.reviewer_sig):
            _reject(403, "review_requires_human_signature")
        try:  # atomic nonce burn (PK uniqueness)
            s.add(UsedNonce(nonce=payload["n"]))
            s.commit()
        except IntegrityError:
            s.rollback()
            _reject(403, "replay")
        s.add(Transfer(tx_id=req.tx.id, beneficiary_rib=req.tx.beneficiary_rib,
                       amount_tnd=str(req.tx.amount_tnd), mode="guarded", decision=payload["d"]))
        s.commit()
        return {"executed": True, "tx_id": req.tx.id, "decision": payload["d"]}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(503, {"executed": False, "reason": f"fail_closed:{type(e).__name__}"}) from e


@app.post("/execute_transfer")
def execute_transfer(req: TransferIn) -> dict:
    return execute(req)


@app.post("/unguarded/execute_transfer")
def unguarded(req: TransferIn) -> dict:
    if os.environ.get("TUNANCE_SANDBOX_UNGUARDED") != "1":
        _reject(404, "disabled")
    s = get_session(get_engine())
    s.add(Transfer(tx_id=req.tx.id, beneficiary_rib=req.tx.beneficiary_rib,
                   amount_tnd=str(req.tx.amount_tnd), mode="unguarded_sandbox"))
    s.commit()
    return {"executed": True, "tx_id": req.tx.id, "mode": "unguarded_sandbox"}


@app.get("/transfers")
def transfers() -> list[dict]:
    s = get_session(get_engine())
    return [{"tx_id": t.tx_id, "rib": t.beneficiary_rib, "amount_tnd": t.amount_tnd, "mode": t.mode}
            for t in s.query(Transfer).all()]
