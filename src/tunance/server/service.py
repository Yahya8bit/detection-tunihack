"""assess_security_risk core: the ONLY place decision tokens are issued.

Documents are loaded from the store by invoice_ref; the caller cannot omit them to obtain ALLOW.
Token binds canonical(tx) + sha256 of every store document of that invoice.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tunance.agents.llm import offline
from tunance.context import Context
from tunance.contracts import AssessmentRequest, DocumentIn, Verdict
from tunance.engine import audit, token
from tunance.engine.decision import assess as sequential_assess
from tunance.store import models as m
from tunance.store.models import Document

_MIME = {".pdf": "application/pdf", ".txt": "text/plain"}


class InvoiceNotFound(Exception):
    pass


def store_docs(s: Session, invoice_ref: str | None) -> list[Document]:
    if not invoice_ref:
        return []
    return list(s.scalars(select(Document).where(Document.invoice_ref == invoice_ref)))


def to_input(d: Document) -> DocumentIn:
    p = Path(d.path)
    mime = _MIME.get(p.suffix.lower(), "application/octet-stream")
    return DocumentIn(doc_id=d.doc_id, filename=p.name, mime=mime, kind=d.kind,  # type: ignore[arg-type]
                      bytes_b64=base64.b64encode(p.read_bytes()).decode())


_MASTER_TABLES = {"users": m.User, "suppliers": m.Supplier, "purchase_orders": m.PurchaseOrder,
                  "tx_history": m.TxHistory, "approvals": m.Approval, "change_requests": m.ChangeRequest,
                  "documents": m.Document}


def company_domains(s: Session) -> list[str]:
    return sorted({d.lower() for c in s.scalars(select(m.Company)) for d in (c.domains or [])})


def master_dict(s: Session) -> dict[str, Any]:
    """Store -> master.json schema: what lane B detectors read from ctx.extras["master"]."""
    out: dict[str, Any] = {k: [{c.name: getattr(r, c.name) for c in t.__table__.columns} for r in s.scalars(select(t))]
                           for k, t in _MASTER_TABLES.items()}
    out["company"] = {"domains": company_domains(s)}
    return out


def _context(s: Session, req: AssessmentRequest) -> Context:
    role = None
    if req.transaction:
        u = s.get(m.User, req.transaction.user_id)
        role = u.role if u else None
    return Context(offline=offline(), extras={"session": s, "master": master_dict(s), "role": role,
                                        "internal_domains": company_domains(s)})


def _assess_fn():
    """Lane C's LangGraph graph if present, else the sequential offline path."""
    try:
        from tunance.agents.graph import assess  # type: ignore[import-not-found]
        return assess
    except ImportError:
        return sequential_assess


def assess_security_risk(s: Session, req: AssessmentRequest) -> Verdict:
    tx = req.transaction
    docs = store_docs(s, tx.invoice_ref if tx else None)
    if tx and tx.invoice_ref and not docs:
        raise InvoiceNotFound(tx.invoice_ref)  # fail closed: no verdict, no token
    stored = [to_input(d) for d in docs]
    # caller docs are analysed too (they can only add findings) but never enter the token hash
    seen = {d.doc_id for d in stored}
    req = req.model_copy(update={"documents": stored + [d for d in req.documents
                                                         if d.doc_id not in seen]})
    ctx = _context(s, req)
    v = _assess_fn()(req, ctx)
    if tx:
        v.decision_token = token.issue(tx, [d.sha256 for d in docs], v.decision)
    v.audit_hash = audit.append(s, {
        "request_id": req.request_id, "decision": v.decision, "risk_score": v.risk_score,
        "codes": [f.code for f in v.findings],
        "binding": token.binding_hash(tx, [d.sha256 for d in docs]) if tx else None,
    })
    return v


def run_module(name: str, s: Session, req: AssessmentRequest) -> dict[str, Any]:
    from tunance import modules

    r = getattr(modules, name).run(req, _context(s, req))
    return r.model_dump(mode="json")


def db_url_env() -> str | None:
    return os.environ.get("TUNANCE_DB")
