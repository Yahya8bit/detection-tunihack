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

def own_account_request():
    import json
    raw = json.loads((service.DATA / "test_workers_3_4_5_6" / "requests" / "own_account.json").read_text(encoding="utf8"))
    return json.loads(service._financial_request(raw).model_dump_json())


def test_clean_request_is_accepted_and_needs_no_review(client):
    rec = client.post("/api/inspect", json=own_account_request()).json()
    assert rec["decision"] == "ACCEPT" and rec["source"] == "agent"
    assert rec["review_status"] == "not_required"
    assert rec["diagnostic"]["execution_allowed"] is False
    assert client.get("/api/inspections?view=pending").json() == []
    assert len(client.get("/api/inspections?view=history").json()) == 1


@pytest.mark.parametrize("name,decision", [("changed_rib", "REJECT"), ("loan_mismatch", "REVIEW"),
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


def test_altered_request_is_inspected_live_not_cached(client):
    body = own_account_request()
    assert client.post("/api/inspect", json=body).json()["decision"] == "ACCEPT"
    body["requested_operation"]["type"] = "transfer"
    body["requested_operation"]["amount_millimes"] = 999_999_000_000
    rec = client.post("/api/inspect", json=body).json()
    assert rec["decision"] != "ACCEPT" and rec["review_status"] == "pending"


def test_unknown_principal_is_never_accepted(client):
    body = own_account_request()
    body["user_id"] = "USER-99"
    rec = client.post("/api/inspect", json=body).json()
    assert rec["decision"] != "ACCEPT" and rec["review_status"] == "pending"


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
    assert rec["source"] == "manual_upload" and rec["decision"] == "REJECT"
    assert rec["upload_name"] == "sample:changed_rib"


@pytest.mark.parametrize("bad", ["../secret", "nope", "a/b", ""])
def test_manual_sample_rejects_unknown_or_unsafe_ids(client, bad):
    assert client.post("/api/manual/sample", json={"request_id": bad}).status_code == 422


def test_manual_upload_of_new_document_is_never_auto_accepted(client):
    rec = upload(client).json()
    assert rec["source"] == "manual_upload"
    assert rec["decision"] in ("REVIEW", "REJECT", "NO_VERDICT")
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


def test_accepted_items_cannot_be_decided(client):
    rid = client.post("/api/inspect", json=own_account_request()).json()["id"]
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
    n = len(service.list_samples())
    added = service.seed_samples()
    assert added >= n + 2          # samples + 2 manual + the synthetic history
    assert service.seed_samples() == 0
    assert len(client.get("/api/inspections?source=agent", params={"limit": 200}).json()) == added - 2
    assert len(client.get("/api/inspections?source=manual_upload").json()) == 2
    assert len(client.get("/api/inspections?decision=REJECT").json()) >= 3
    assert client.get("/api/inspections?source=bogus").status_code == 422
    stats = client.get("/api/stats").json()
    assert stats["total"] == added and stats["by_review_status"]["pending"] >= 7
    assert stats["by_decision"]["ACCEPT"] >= 1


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
    health = client.get("/api/health").json()
    assert health["mode"] == "hybrid_live" and health["workers"] == 6 and health["demo"] is False


def test_stats_report_amounts_in_millimes(client, fixture_request):
    for name in ("large_transfer", "changed_rib", "prompt_attack", "loan_mismatch"):
        client.post("/api/inspect", json=fixture_request(name))
    rows = client.get("/api/inspections?view=all&limit=200").json()
    stats = client.get("/api/stats").json()

    def total(decision=None, review=None):
        return sum((r["request"]["requested_operation"].get("amount_millimes") or 0) for r in rows
                   if (decision is None or r["decision"] == decision) and (review is None or r["review_status"] == review))
    for d in ("ACCEPT", "REVIEW", "REJECT", "NO_VERDICT"):
        assert stats["amount_millimes_by_decision"][d] == total(d)
    assert stats["amount_millimes_by_review_status"]["pending"] == total(review="pending") > 0
    # a human rejection moves the amount from pending to rejected
    target = next(r for r in rows if r["review_status"] == "pending" and (r["request"]["requested_operation"].get("amount_millimes") or 0) > 0)
    amount = target["request"]["requested_operation"]["amount_millimes"]
    before = stats["amount_millimes_by_review_status"]["pending"]
    client.post(f"/api/inspections/{target['id']}/decision", json={"decision": "reject", "reviewer": "T"})
    after = client.get("/api/stats").json()["amount_millimes_by_review_status"]
    assert after["rejected"] == amount and after["pending"] == before - amount


def test_trends_are_zero_filled_and_match_stats(client):
    service.seed_samples()
    days = client.get("/api/trends?days=14").json()
    assert len(days) == 14
    assert [d["date"] for d in days] == sorted(d["date"] for d in days)
    stats = client.get("/api/stats").json()
    for decision in ("ACCEPT", "REVIEW", "REJECT", "NO_VERDICT"):
        assert sum(d[decision] for d in days) == stats["amount_millimes_by_decision"][decision]
    assert sum(d["count"] for d in days) == stats["total"]
    wide = client.get("/api/trends?days=30").json()
    assert len(wide) == 30 and any(d["count"] == 0 for d in wide)   # gaps are present as zeros, not skipped


def test_trends_only_count_the_requested_window(client):
    service.seed_samples()
    assert sum(d["count"] for d in client.get("/api/trends?days=1").json()) < 9
    assert client.get("/api/trends?days=0").status_code == 422
    assert client.get("/api/trends?days=91").status_code == 422


# ------------------------------------------------------------------ demo helpers
def test_demo_endpoints_are_off_by_default(client):
    assert client.post("/api/demo/run", json={"request_id": "own_account"}).status_code == 404
    assert client.post("/api/demo/reset").status_code == 404


def test_demo_run_and_reset(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DEMO", "1")
    assert client.get("/api/health").json()["demo"] is True
    rec = client.post("/api/demo/run", json={"request_id": "own_account"}).json()
    assert rec["source"] == "agent" and rec["decision"] == "ACCEPT"
    assert client.post("/api/demo/run", json={"request_id": "../x"}).status_code == 422
    seeded = client.post("/api/demo/reset").json()["seeded"]
    assert seeded > 10
    assert client.get("/api/stats").json()["total"] == seeded
