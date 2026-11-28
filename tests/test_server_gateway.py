from datetime import datetime
from decimal import Decimal

import pytest
from fastapi import HTTPException
from gateway.payments_gateway import TransferIn, execute

from tunance.contracts import AssessmentRequest, Transaction
from tunance.engine import token
from tunance.server import service
from tunance.store.db import get_engine, get_session
from tunance.store.models import Transfer
from tunance.store.seed import add_document, load


@pytest.fixture
def s(tmp_path, monkeypatch):
    monkeypatch.setenv("TUNANCE_TOKEN_SECRET", "s")
    monkeypatch.setenv("TUNANCE_REVIEWER_KEY", "r")
    monkeypatch.setenv("TUNANCE_OFFLINE", "1")
    monkeypatch.setenv("TUNANCE_DB", f"sqlite:///{tmp_path}/t.db")
    eng = get_engine()
    load(engine=eng)
    f = tmp_path / "inv.pdf"
    _pdf(f, "Facture INV-1")
    ses = get_session(eng)
    add_document(ses, "D1", f, invoice_ref="INV-1")
    return ses


def _pdf(path, text):
    import pymupdf  # real PDF: an unparseable file makes the document detector error -> REVIEW (fail-closed)
    d = pymupdf.open()
    d.new_page().insert_text((72, 72), text)
    d.save(path)


def tx(**kw):
    d = {"id": "t1", "user_id": "U001", "amount_tnd": Decimal(100), "beneficiary_name": "SARL Fournisseur Demo 01",
             "beneficiary_rib": "x", "invoice_ref": "INV-1", "requested_at": datetime(2026, 11, 28, 10)}
    return Transaction(**{**d, **kw})


def issue(s, t, decision="ALLOW"):
    docs = [d.sha256 for d in service.store_docs(s, t.invoice_ref)]
    return token.issue(t, docs, decision)


def rejects(s, req, reason, code=403):
    with pytest.raises(HTTPException) as e:
        execute(req, s)
    assert e.value.status_code == code and e.value.detail["reason"] == reason
    assert s.query(Transfer).count() == 0 or reason == "replay"


def test_assess_issues_token_and_gateway_executes(s):
    v = service.assess_security_risk(s, AssessmentRequest(request_id="r", transaction=tx()))
    assert v.decision == "ALLOW", [(f.code, f.evidence) for f in v.findings]
    assert v.decision_token and v.audit_hash
    assert execute(TransferIn(tx=tx(), token=v.decision_token), s)["executed"]
    rejects(s, TransferIn(tx=tx(), token=v.decision_token), "replay")


def test_caller_cannot_omit_document(s):
    with pytest.raises(service.InvoiceNotFound):
        service.assess_security_risk(
            s, AssessmentRequest(request_id="r", transaction=tx(invoice_ref="NOPE")))
    v = service.assess_security_risk(s, AssessmentRequest(request_id="r", transaction=tx(), documents=[]))
    assert v.decision_token  # store doc was loaded regardless of caller documents=[]


def test_rejections(s):
    rejects(s, TransferIn(tx=tx()), "missing_or_malformed")
    rejects(s, TransferIn(tx=tx(), token="a.b"), "bad_signature")
    t = issue(s, tx())
    rejects(s, TransferIn(tx=tx(amount_tnd=Decimal(999)), token=t), "tx_or_document_mismatch")
    rejects(s, TransferIn(tx=tx(beneficiary_rib="attacker"), token=t), "tx_or_document_mismatch")
    rejects(s, TransferIn(tx=tx(), token=token.issue(tx(), [], "ALLOW")), "tx_or_document_mismatch")
    rejects(s, TransferIn(tx=tx(), token=token.issue(tx(), ["x"], "ALLOW", now=0)), "expired")
    rejects(s, TransferIn(tx=tx(), token=issue(s, tx(), "BLOCK")), "decision_block")


def test_document_swap_after_token_rejected(s, tmp_path):
    t = issue(s, tx())
    f = tmp_path / "inv.pdf"
    _pdf(f, "Facture INV-1 tampered")
    add_document(s, "D1", f, invoice_ref="INV-1")  # store doc replaced -> new sha
    rejects(s, TransferIn(tx=tx(), token=t), "tx_or_document_mismatch")


def test_review_needs_human_signature(s):
    t = issue(s, tx(), "REVIEW")
    rejects(s, TransferIn(tx=tx(), token=t), "review_requires_human_signature")
    rejects(s, TransferIn(tx=tx(), token=t, reviewer_id="U002", reviewer_sig="bad"),
            "review_requires_human_signature")
    p = token.verify(t, tx(), [d.sha256 for d in service.store_docs(s, "INV-1")])
    sig = token.reviewer_sign(p, "U002")
    assert execute(TransferIn(tx=tx(), token=t, reviewer_id="U002", reviewer_sig=sig), s)["executed"]


def test_fail_closed_without_keys(s, monkeypatch):
    t = issue(s, tx())
    monkeypatch.delenv("TUNANCE_TOKEN_SECRET")
    rejects(s, TransferIn(tx=tx(), token=t), "missing_key:TUNANCE_TOKEN_SECRET")


def test_fail_closed_on_internal_error(s, monkeypatch):
    t = issue(s, tx())
    monkeypatch.setattr("gateway.payments_gateway.store_docs", lambda *a: 1 / 0)
    rejects(s, TransferIn(tx=tx(), token=t), "fail_closed:ZeroDivisionError", 503)


def test_unguarded_disabled_by_default(s):
    from fastapi.testclient import TestClient
    from gateway.payments_gateway import app
    c = TestClient(app)
    body = {"tx": tx().model_dump(mode="json")}
    assert c.post("/unguarded/execute_transfer", json=body).status_code == 404
    assert c.post("/execute_transfer", json=body).status_code == 403


def test_context_gives_detectors_master_and_role(s):
    from tunance.server.service import _context, master_dict
    md = master_dict(s)
    assert {"users", "suppliers", "purchase_orders", "tx_history", "approvals", "change_requests"} <= set(md)
    assert any(x["supplier_id"] == "S001" and x["rib"] for x in md["suppliers"])
    ctx = _context(s, AssessmentRequest(request_id="r", transaction=tx()))
    assert ctx.extras["role"] == "accountant" and ctx.extras["master"]["suppliers"]
