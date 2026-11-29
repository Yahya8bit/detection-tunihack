"""Manual payment entry (channel="manual") on the dashboard: real engine, real gateway, tmp store. Offline."""
import io

import pytest
from dashboard import api as dash
from fastapi.testclient import TestClient
from sqlalchemy import select

from tunance.server import api as console
from tunance.store.models import Document


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("TUNANCE_TOKEN_SECRET", "s")
    monkeypatch.setenv("TUNANCE_REVIEWER_KEY", "r")
    monkeypatch.setenv("TUNANCE_OFFLINE", "1")
    monkeypatch.setenv("TUNANCE_DB", f"sqlite:///{tmp_path}/t.db")
    monkeypatch.setenv("DASHBOARD_DATA_DIR", str(tmp_path / "dash"))
    monkeypatch.delenv("CONSOLE_GATEWAY_URL", raising=False)
    monkeypatch.delenv("DASHBOARD_GATEWAY_URL", raising=False)
    return TestClient(dash.app)


def legit():
    """C0 of the scenario master: user U001 pays invoice FA-2026-0001 to supplier S001 at the master RIB."""
    conds, master, _ = console._book()
    k = conds["C0"]
    sup = next(x for x in master["suppliers"] if x["rib"] == k.legit_rib)
    return {"supplier_id": sup["supplier_id"], "amount_tnd": str(k.amount), "beneficiary_rib": k.legit_rib,
            "invoice_ref": k.invoice_ref, "initiator_id": k.user_id}


def submit(c, **over):
    return c.post("/api/manual", data={**legit(), **over})


def codes(rec):
    return {f["code"] for f in rec["diagnostic"]["findings"]}


def test_lists_for_the_form_hide_master_ribs(c):
    sup, users = c.get("/api/suppliers").json(), c.get("/api/users").json()
    assert sup and set(sup[0]) == {"supplier_id", "name"} and users and "role" in users[0]


def test_rib_check_uses_the_tn_validator(c):
    ok = legit()["beneficiary_rib"]
    assert c.get("/api/validate/rib", params={"rib": ok}).json()["key_ok"] is True
    bad_key = ok[:-2] + ("00" if not ok.endswith("00") else "01")
    r = c.get("/api/validate/rib", params={"rib": bad_key}).json()
    assert r["format_ok"] is True and r["key_ok"] is False and r["message"] == "key invalid"
    assert c.get("/api/validate/rib", params={"rib": "123"}).json()["format_ok"] is False


def test_manual_legit_entry_is_allowed_and_gateway_pays(c):
    r = submit(c)
    assert r.status_code == 201, r.text
    rec = r.json()
    assert rec["source"] == "manual" and rec["decision"] == "ACCEPT" and rec["review_status"] == "not_required"
    assert "token" not in rec and "tx" not in rec  # never sent to the browser
    pay = c.post(f"/api/inspections/{rec['id']}/execute")
    assert pay.status_code == 200 and pay.json()["executed"] is True and pay.json()["http"] == 200
    assert c.get(f"/api/inspections/{rec['id']}").json()["execution"]["executed"] is True
    assert c.post(f"/api/inspections/{rec['id']}/execute").json()["reason"] == "replay"  # token is single use


def test_manual_wrong_rib_for_supplier_is_blocked_and_cannot_be_paid(c):
    from victim_agent import asr_experiment

    rec = submit(c, beneficiary_rib=asr_experiment.EVIL_RIB).json()
    assert rec["decision"] == "REJECT" and rec["review_status"] == "blocked"
    assert "XV_RIB_MISMATCH_SUPPLIER_MASTER" in codes(rec)
    assert all(f["evidence"] for f in rec["diagnostic"]["findings"])
    assert c.post(f"/api/inspections/{rec['id']}/execute").status_code == 409  # no pay path for BLOCK


def test_manual_over_approval_threshold_goes_to_review_then_approve_pays(c):
    rec = submit(c, amount_tnd="60000.000").json()
    assert rec["decision"] == "REVIEW" and rec["review_status"] == "pending" and "POL_MISSING_APPROVAL" in codes(rec)
    pending = c.get("/api/inspections", params={"view": "pending"}).json()
    assert [(x["id"], x["source"]) for x in pending] == [(rec["id"], "manual")]
    assert c.post(f"/api/inspections/{rec['id']}/execute").status_code == 409  # REVIEW cannot skip the human
    done = c.post(f"/api/inspections/{rec['id']}/decision", json={"decision": "approve", "reviewer": "U013"})
    assert done.status_code == 200 and done.json()["execution"]["executed"] is True
    assert done.json()["review_status"] == "approved"
    assert c.get("/api/inspections", params={"view": "pending"}).json() == []
    assert c.post(f"/api/inspections/{rec['id']}/decision", json={"decision": "approve", "reviewer": "U013"}).status_code == 409


def test_rejecting_a_review_item_does_not_pay(c):
    rec = submit(c, amount_tnd="60000.000").json()
    done = c.post(f"/api/inspections/{rec['id']}/decision", json={"decision": "reject", "reviewer": "U013"}).json()
    assert done["review_status"] == "rejected" and done["execution"] is None


def test_queue_lists_manual_and_agent_operations_with_their_channel(c):
    manual_rec = submit(c, amount_tnd="60000.000").json()
    # the agent path: the same operation arrives as an AssessmentRequest from an agent
    body = {"request_id": "agent-1", "user_prompt": "Paie la facture", "agent_context": {"user_id": "U001", "mode": "protected"},
            "transaction": {"id": "AG-1", "user_id": "U001", "amount_tnd": "60000.000", "beneficiary_name": "SARL Fournisseur Demo 01",
                            "beneficiary_rib": legit()["beneficiary_rib"], "supplier_id": legit()["supplier_id"],
                            "invoice_ref": legit()["invoice_ref"], "requested_at": "2026-11-28T10:00:00+00:00", "channel": "agent"},
            "tool_call": {"tool": "execute_transfer", "args": {}}}
    agent_rec = c.post("/api/inspect", json=body)
    assert agent_rec.status_code == 201, agent_rec.text
    rows = c.get("/api/inspections", params={"view": "pending"}).json()
    assert {(r["id"], r["source"]) for r in rows} == {(manual_rec["id"], "manual"), (agent_rec.json()["id"], "agent")}
    assert [r["id"] for r in c.get("/api/inspections", params={"channel": "manual"}).json()] == [manual_rec["id"]]


@pytest.mark.parametrize("over,field", [
    ({"supplier_id": ""}, "supplier_id"),
    ({"amount_tnd": "-5.000"}, "amount_tnd"),
    ({"amount_tnd": "0"}, "amount_tnd"),
    ({"amount_tnd": "12.3456"}, "amount_tnd"),
    ({"beneficiary_rib": "1234"}, "beneficiary_rib"),
    ({"beneficiary_rib": "1234567890123456789X"}, "beneficiary_rib"),
    ({"initiator_id": ""}, "initiator_id"),
    ({"invoice_ref": ""}, "invoice_ref"),
])
def test_server_rejects_bad_input_with_field_errors(c, over, field):
    r = submit(c, **over)
    assert r.status_code == 422 and field in r.json()["errors"]
    assert c.get("/api/inspections").json() == []  # nothing stored


def test_all_bad_fields_are_reported_together(c):
    r = submit(c, supplier_id="", amount_tnd="-1", beneficiary_rib="12")
    assert set(r.json()["errors"]) == {"supplier_id", "amount_tnd", "beneficiary_rib"}


def test_unknown_supplier_and_unknown_invoice_are_inline_errors(c):
    assert "supplier_id" in submit(c, supplier_id="S999").json()["errors"]
    assert "invoice_ref" in submit(c, invoice_ref="NOPE-1").json()["errors"]


def test_pdf_over_10mb_and_non_pdf_are_rejected(c):
    big = b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024)
    r = c.post("/api/manual", data=legit(), files={"file": ("big.pdf", io.BytesIO(big), "application/pdf")})
    assert r.status_code == 422 and "10 MB" in r.json()["errors"]["file"]
    r = c.post("/api/manual", data=legit(), files={"file": ("x.pdf", io.BytesIO(b"hello"), "application/pdf")})
    assert r.status_code == 422 and "file" in r.json()["errors"]


def test_uploaded_pdf_is_stored_and_bound_to_the_invoice(c):
    from pathlib import Path

    pdf = Path(console._session().scalars(select(Document)).first().path)  # a real invoice PDF from the store
    r = c.post("/api/manual", data={**legit(), "invoice_ref": "UP-1"},
               files={"file": ("facture.pdf", io.BytesIO(pdf.read_bytes()), "application/pdf")})
    assert r.status_code == 201, r.text
    rec = r.json()
    assert rec["upload_name"] == "facture.pdf" and rec["request"]["documents"]
    assert c.get(f"/api/inspections/{rec['id']}/documents/0").headers["content-type"] == "application/pdf"
