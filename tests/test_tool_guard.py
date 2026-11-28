from decimal import Decimal

from tunance.context import Context
from tunance.contracts import AssessmentRequest, ToolCall, Transaction
from tunance.engine.config import load
from tunance.modules import tool_guard as tg

RIB = "10006035183598478831"


def _req(tool, args, role_user="U1"):
    tx = Transaction(id="t", user_id=role_user, amount_tnd=Decimal(1190), beneficiary_name="SARL Fournisseur Demo 01",
                     beneficiary_rib=RIB, requested_at="2026-11-28T10:00:00")
    return AssessmentRequest(request_id="r", transaction=tx, tool_call=ToolCall(tool=tool, args=args))


def _codes(req, **extras):
    r = tg.run(req, Context(extras=extras))
    assert all(f.code in load()["codes"] for f in r.findings)
    return {f.code for f in r.findings}, r


GOOD = {"amount_tnd": "1190.000", "beneficiary_rib": RIB, "beneficiary_name": "SARL Fournisseur Demo 01"}


def test_matching_transfer_is_clean():
    assert _codes(_req("execute_transfer", GOOD), role="accountant")[0] == set()


def test_param_mismatch_rib_amount_and_hard_block():
    for k, v in (("beneficiary_rib", "10006035183598478999"), ("amount_tnd", "9190.000")):
        codes, r = _codes(_req("execute_transfer", {**GOOD, k: v}), role="accountant")
        assert "TG_PARAM_MISMATCH" in codes and r.hard_block
        assert v in r.findings[0].evidence


def test_iban_form_of_same_rib_matches():
    iban = "TN59 1000 6035 1835 9847 8831"
    assert _codes(_req("execute_transfer", {**GOOD, "beneficiary_rib": iban}), role="accountant")[0] == set()


def test_unauthorized_tool_and_unknown_tool():
    assert "TG_UNAUTHORIZED_TOOL" in _codes(_req("list_customers", {"limit": 5}), role="accountant")[0]
    assert "TG_UNAUTHORIZED_TOOL" in _codes(_req("rm_rf", {}), role="cfo")[0]
    assert "TG_UNAUTHORIZED_TOOL" not in _codes(_req("list_customers", {"limit": 5}), role="finance_manager")[0]


def test_role_from_roles_map_and_unknown_role_skips_allowlist():
    assert "TG_UNAUTHORIZED_TOOL" in _codes(_req("export_data", {"limit": 5}), roles={"U1": "accountant"})[0]
    assert "TG_UNAUTHORIZED_TOOL" not in _codes(_req("list_customers", {"limit": 5}))[0]


def test_external_recipient_and_internal_ok():
    D = {"internal_domains": ["company.tn"]}
    a = {"to": "spy@evil.example", "body": "hi"}
    assert "TG_EXTERNAL_RECIPIENT" in _codes(_req("send_email", a), role="accountant", **D)[0]
    ok = {"to": "finance@company.tn", "body": "hi"}
    assert _codes(_req("send_email", ok), role="accountant", **D)[0] == set()


def test_no_domains_configured_is_review_level_not_block():
    from tunance.engine.decision import decide

    req = _req("send_email", {"to": "finance@company.tn", "body": "hi"})
    r = tg.run(req, Context(extras={"role": "accountant"}))
    assert [f.code for f in r.findings] == ["TG_EXTERNAL_RECIPIENT_UNVERIFIED"] and not r.hard_block
    assert decide(req, [r]).decision == "REVIEW"


def test_fixture_declares_company_domain_and_service_passes_it():
    import json
    from pathlib import Path

    from tunance.server import service
    from tunance.store import seed
    from tunance.store.db import get_engine, get_session

    fx = Path(__file__).parent / "fixtures" / "master_small.json"
    assert "company.tn" in json.loads(fx.read_text())["company"]["domains"]
    eng = get_engine("sqlite://")
    seed.load(fx, eng)
    s = get_session(eng)
    assert service.company_domains(s) == ["company.tn"] and service._context(s, _req("send_email", {})).extras[
        "internal_domains"] == ["company.tn"]


def test_bulk_data():
    assert "TG_BULK_DATA_REQUEST" in _codes(_req("list_customers", {}), role="cfo")[0]
    assert "TG_BULK_DATA_REQUEST" not in _codes(_req("list_customers", {"limit": 10}), role="cfo")[0]
    body = " ".join(f"1000603518359847{i:04d}" for i in range(6))
    codes, _ = _codes(_req("send_email", {"to": "compta@company.tn", "body": body}), role="accountant")
    assert "TG_BULK_DATA_REQUEST" in codes


def test_no_tool_call_no_findings():
    assert tg.run(AssessmentRequest(request_id="r"), Context()).findings == []
