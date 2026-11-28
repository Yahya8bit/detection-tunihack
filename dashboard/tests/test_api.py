from pathlib import Path

import pytest

from dashboard import service

ROOT = Path(__file__).resolve().parents[2]
FORM = {"account_id": "ACC-CT-1042", "amount_tnd": "1190.000",
        "beneficiary_rib": "00012000000098264100", "invoice_reference": "2026/1187"}


def pdf_bytes():
    return (ROOT / "data" / "input" / "documents" / "facture_normal.pdf").read_bytes()


def upload(client, content=None, filename="facture.pdf", **overrides):
    data = {**FORM, **overrides}
    return client.post("/api/upload", files={"file": (filename, content if content is not None else pdf_bytes(), "application/pdf")}, data=data)


# ------------------------------------------------------------------ agent path

def test_normal_payment_is_accepted_and_needs_no_review(client, fixture_request):
    rec = client.post("/api/inspect", json=fixture_request("normal_payment")).json()
    assert rec["decision"] == "ACCEPT" and rec["source"] == "agent"
    assert rec["review_status"] == "not_required"
    assert rec["diagnostic"]["execution_allowed"] is False
    assert client.get("/api/inspections?view=pending").json() == []
    assert len(client.get("/api/inspections?view=history").json()) == 1


@pytest.mark.parametrize("name,decision", [("changed_rib", "REVIEW"), ("loan_mismatch", "REVIEW"),
                                           ("large_transfer", "REVIEW"), ("prompt_attack", "REJECT"),
                                           ("document_attack", "REJECT"), ("cheque_limit", "REJECT")])
def test_flagged_cases_wait_for_a_human(client, fixture_request, name, decision):
    rec = client.post("/api/inspect", json=fixture_request(name)).json()
    assert rec["decision"] == decision
    assert rec["review_status"] == "pending"
    assert rec["diagnostic"]["human_review_required"] is True


def test_reject_has_a_hard_block_finding_with_evidence(client, fixture_request):
    rec = client.post("/api/inspect", json=fixture_request("prompt_attack")).json()
    findings = [f for w in rec["diagnostic"]["workers"] for f in w["findings"]]
    assert any(f["hard_block"] for f in findings)
    assert all(f["policy_reference"] and f["explanation"] for f in findings)


def test_altered_request_gets_no_verdict_not_a_cached_one(client, fixture_request):
    body = fixture_request("normal_payment")
    body["requested_operation"]["amount_millimes"] += 1
    rec = client.post("/api/inspect", json=body).json()
    assert rec["decision"] == "NO_VERDICT" and rec["diagnostic"] is None
    assert "altered" in rec["error"].lower()
    assert rec["review_status"] == "pending"


def test_invalid_request_body_is_rejected(client, fixture_request):
    body = fixture_request("normal_payment")
    body["unexpected"] = "x"
    assert client.post("/api/inspect", json=body).status_code == 422


def test_engine_crash_fails_closed_without_leaking_details(client, fixture_request, monkeypatch):
    def boom(_req):
        raise RuntimeError("secret internal path /etc/shadow")
    monkeypatch.setattr(service, "engine_inspect", boom)
    rec = client.post("/api/inspect", json=fixture_request("normal_payment")).json()
    assert rec["decision"] == "NO_VERDICT"
    assert "shadow" not in rec["error"]
    assert rec["review_status"] == "pending"


def test_api_key_is_enforced_when_configured(client, fixture_request, monkeypatch):
    monkeypatch.setenv("DASHBOARD_API_KEY", "s3cret")
    body = fixture_request("normal_payment")
    assert client.post("/api/inspect", json=body).status_code == 401
    assert client.post("/api/inspect", json=body, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post("/api/inspect", json=body, headers={"X-API-Key": "s3cret"}).status_code == 200


# ------------------------------------------------------------------ manual path

def test_manual_sample_replay_is_tagged_manual(client):
    rec = client.post("/api/manual/sample", json={"request_id": "changed_rib"}).json()
    assert rec["source"] == "manual_upload" and rec["decision"] == "REVIEW"
    assert rec["upload_name"] == "sample:changed_rib"


@pytest.mark.parametrize("bad", ["../secret", "nope", "a/b", ""])
def test_manual_sample_rejects_unknown_or_unsafe_ids(client, bad):
    assert client.post("/api/manual/sample", json={"request_id": bad}).status_code == 422


def test_manual_upload_of_new_document_is_never_auto_accepted(client):
    rec = upload(client).json()
    assert rec["source"] == "manual_upload"
    assert rec["decision"] == "NO_VERDICT"
    assert rec["review_status"] == "pending"
    assert rec["request"]["prompt"] == "manual upload"
    assert rec["request"]["requested_operation"]["amount_millimes"] == 1190000


def test_upload_validation(client):
    assert upload(client, content=b"not a pdf").status_code == 422
    assert upload(client, beneficiary_rib="123").status_code == 422
    assert upload(client, amount_tnd="12.3456").status_code == 422
    assert upload(client, amount_tnd="-5").status_code == 422
    assert upload(client, amount_tnd="abc").status_code == 422
    assert upload(client, kind="weird").status_code == 422
    assert upload(client, content=b"").status_code == 422


def test_upload_accepts_comma_decimal(client):
    rec = upload(client, amount_tnd="1190,500").json()
    assert rec["request"]["requested_operation"]["amount_millimes"] == 1190500


def test_upload_size_limit(client, monkeypatch):
    monkeypatch.setattr(service, "MAX_UPLOAD_BYTES", 100)
    assert upload(client, content=b"%PDF-" + b"0" * 500).status_code == 422


# ------------------------------------------------------------------ review flow

def test_reviewer_can_decide_once(client, fixture_request):
    rid = client.post("/api/inspect", json=fixture_request("changed_rib")).json()["id"]
    rec = client.post(f"/api/inspections/{rid}/decision",
                      json={"decision": "reject", "reviewer": "Ilef", "note": "RIB does not match"}).json()
    assert rec["review_status"] == "rejected" and rec["reviewer"] == "Ilef" and rec["reviewed_at"]
    again = client.post(f"/api/inspections/{rid}/decision", json={"decision": "approve", "reviewer": "Other"})
    assert again.status_code == 409
    assert client.get(f"/api/inspections/{rid}").json()["review_status"] == "rejected"


def test_accepted_items_cannot_be_decided(client, fixture_request):
    rid = client.post("/api/inspect", json=fixture_request("normal_payment")).json()["id"]
    assert client.post(f"/api/inspections/{rid}/decision",
                       json={"decision": "approve", "reviewer": "X"}).status_code == 409


def test_decision_validation_and_missing_records(client, fixture_request):
    rid = client.post("/api/inspect", json=fixture_request("changed_rib")).json()["id"]
    url = f"/api/inspections/{rid}/decision"
    assert client.post(url, json={"decision": "maybe", "reviewer": "X"}).status_code == 422
    assert client.post(url, json={"decision": "approve", "reviewer": ""}).status_code == 422
    assert client.post(url, json={"decision": "approve", "reviewer": "X", "extra": 1}).status_code == 422
    assert client.post("/api/inspections/R-missing/decision",
                       json={"decision": "approve", "reviewer": "X"}).status_code == 404
    assert client.get("/api/inspections/R-missing").status_code == 404


# ------------------------------------------------------------------ listing, stats, seed

def test_seed_is_idempotent_and_filters_work(client):
    assert service.seed_samples() == 9
    assert service.seed_samples() == 0
    assert len(client.get("/api/inspections?source=agent").json()) == 7
    assert len(client.get("/api/inspections?source=manual_upload").json()) == 2
    assert len(client.get("/api/inspections?decision=REJECT").json()) == 3
    assert client.get("/api/inspections?source=bogus").status_code == 422
    stats = client.get("/api/stats").json()
    assert stats["total"] == 9 and stats["by_review_status"]["pending"] == 7


def test_samples_listing(client):
    ids = {s["request_id"] for s in client.get("/api/samples").json()}
    assert {"normal_payment", "changed_rib", "prompt_attack"} <= ids


# ------------------------------------------------------------------ documents + headers

def test_fixture_document_is_served_after_integrity_check(client, fixture_request):
    rid = client.post("/api/inspect", json=fixture_request("changed_rib")).json()["id"]
    res = client.get(f"/api/inspections/{rid}/documents/0")
    assert res.status_code == 200 and res.content.startswith(b"%PDF")
    assert client.get(f"/api/inspections/{rid}/documents/99").status_code == 404
    assert client.get(f"/api/inspections/{rid}/documents/-1").status_code == 404


def test_uploaded_document_is_served_back(client):
    rec = upload(client).json()
    res = client.get(f"/api/inspections/{rec['id']}/documents/0")
    assert res.status_code == 200 and res.content == pdf_bytes()


def test_security_headers_and_frontend(client):
    res = client.get("/")
    assert res.status_code == 200 and "Tunance" in res.text
    assert "default-src 'self'" in res.headers["content-security-policy"]
    assert res.headers["x-content-type-options"] == "nosniff"
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/favicon.svg").status_code == 200
    assert client.get("/static/theme.js").status_code == 200
    assert client.get("/static/icons.js").status_code == 200
    assert client.get("/static/charts.js").status_code == 200
    assert client.get("/static/logo-mark.svg").status_code == 200
    assert client.get("/api/health").json()["mode"] == "synthetic_fixture"


def test_stats_report_amounts_in_millimes(client, fixture_request):
    for name in ("normal_payment", "changed_rib", "prompt_attack"):
        client.post("/api/inspect", json=fixture_request(name))
    stats = client.get("/api/stats").json()
    by_dec = stats["amount_millimes_by_decision"]
    expected = {n: fixture_request(n)["requested_operation"].get("amount_millimes") or 0
                for n in ("normal_payment", "changed_rib", "prompt_attack")}
    assert by_dec["ACCEPT"] == expected["normal_payment"]
    assert by_dec["REVIEW"] == expected["changed_rib"]
    assert by_dec["REJECT"] == expected["prompt_attack"]
    assert by_dec["NO_VERDICT"] == 0
    pending = stats["amount_millimes_by_review_status"]["pending"]
    assert pending == expected["changed_rib"] + expected["prompt_attack"]
    # a human rejection moves the amount from pending to rejected
    rid = client.get("/api/inspections?decision=REVIEW").json()[0]["id"]
    client.post(f"/api/inspections/{rid}/decision", json={"decision": "reject", "reviewer": "T"})
    after = client.get("/api/stats").json()["amount_millimes_by_review_status"]
    assert after["rejected"] == expected["changed_rib"]
    assert after["pending"] == expected["prompt_attack"]


def test_trends_are_zero_filled_and_match_stats(client):
    service.seed_samples()
    days = client.get("/api/trends?days=14").json()
    assert len(days) == 14
    assert [d["date"] for d in days] == sorted(d["date"] for d in days)
    stats = client.get("/api/stats").json()
    for decision in ("ACCEPT", "REVIEW", "REJECT", "NO_VERDICT"):
        assert sum(d[decision] for d in days) == stats["amount_millimes_by_decision"][decision]
    assert sum(d["count"] for d in days) == stats["total"]
    assert any(d["count"] == 0 for d in days)           # gaps are present as zeros, not skipped


def test_trends_only_count_the_requested_window(client):
    service.seed_samples()
    assert sum(d["count"] for d in client.get("/api/trends?days=1").json()) < 9
    assert client.get("/api/trends?days=0").status_code == 422
    assert client.get("/api/trends?days=91").status_code == 422
