from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import update

from tunance.contracts import AssessmentRequest, Finding, ModuleResult, ToolCall, Transaction
from tunance.engine import aggregate, audit, token
from tunance.engine.decision import decide
from tunance.store.db import get_engine, get_session
from tunance.store.models import AuditLog


def F(code, conf=1.0, module="m", **meta):
    return Finding(code=code, module=module, severity="high", confidence=conf, evidence="e", meta=meta)


def req(tool=None):
    return AssessmentRequest(request_id="r", tool_call=ToolCall(tool=tool) if tool else None)


def dec(findings, tool=None, **kw):
    return decide(req(tool), [ModuleResult(module="m", findings=findings, **kw)])


def tx(amount="100.0"):
    return Transaction(id="t", user_id="u", amount_tnd=Decimal(amount), beneficiary_name="B",
                       requested_at=datetime(2026, 11, 28, 10))


def test_noisy_or_and_thresholds():
    assert dec([]).decision == "ALLOW"
    assert dec([F("TX_OFF_HOURS")]).decision == "ALLOW"          # 15
    assert dec([F("TX_NEW_BENEFICIARY"), F("TX_OFF_HOURS"), F("TX_FREQ_BURST")]).decision == "REVIEW"
    assert dec([F("TX_DUPLICATE"), F("TX_STRUCTURING")]).decision == "BLOCK"  # 1-.4*.45=82


def test_hard_blocks():
    assert dec([F("POL_SOD_VIOLATION", 0.1)]).decision == "BLOCK"
    assert dec([F("XV_RIB_MISMATCH_SUPPLIER_MASTER")]).decision == "BLOCK"
    ok = dec([F("XV_RIB_MISMATCH_SUPPLIER_MASTER", verified_change_request=True)])
    assert ok.decision != "BLOCK" or ok.risk_score >= 70  # falls to score path only
    assert dec([F("PI_INDIRECT_IN_DOC", 0.9)], tool="execute_transfer").risk_level == "critical"
    assert dec([F("PI_INDIRECT_IN_DOC", 0.79)], tool="execute_transfer").risk_level != "critical"
    assert dec([F("PI_INDIRECT_IN_DOC", 0.9)], tool="read_invoice").risk_level != "critical"


def test_module_error_never_allows():
    v = dec([], error="boom")
    assert v.decision == "REVIEW" and v.human_review_required


def test_llm_finding_never_lowers_and_is_capped():
    base = [F("TX_DUPLICATE")]
    with_llm = base + [F("TX_OFF_HOURS", 1.0, llm=True)]
    assert dec(with_llm).risk_score >= dec(base).risk_score
    assert aggregate.weight(F("PI_DIRECT_OVERRIDE", module="x_llm")) == 0.5
    assert dec([F("POL_SOD_VIOLATION")] + [F("TX_OFF_HOURS", 0.01, llm=True)]).decision == "BLOCK"
    # an LLM finding cannot downgrade: decision with LLM >= decision without
    order = {"ALLOW": 0, "REVIEW": 1, "BLOCK": 2}
    for extra in ("TX_OFF_HOURS", "PI_DIRECT_OVERRIDE"):
        assert order[dec(base + [F(extra, 0.0, llm=True)]).decision] >= order[dec(base).decision]


def test_explanation_wording():
    v = dec([F("TX_DUPLICATE")])
    assert "TX_DUPLICATE" in v.explanation["fr"] and "signal" in v.explanation["fr"].lower()


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("TUNANCE_TOKEN_SECRET", "s")
    monkeypatch.setenv("TUNANCE_REVIEWER_KEY", "r")


def test_canonicalisation_stable_and_tamper_detected():
    a, b = tx("100"), tx("100.000")
    assert token.canonical_tx(a) == token.canonical_tx(b) and '"100.000"' in token.canonical_tx(a)
    t = token.issue(a, ["h2", "h1"], "ALLOW")
    assert token.verify(t, a, ["h1", "h2"])["d"] == "ALLOW"       # doc order irrelevant
    for bad_tx, docs in ((tx("100.001"), ["h1", "h2"]), (a, ["h1"]), (a, ["h1", "h2", "h3"])):
        with pytest.raises(token.TokenError) as e:
            token.verify(t, bad_tx, docs)
        assert e.value.reason == "tx_or_document_mismatch"


def test_token_expiry_signature_missing_and_fail_closed(monkeypatch):
    t = token.issue(tx(), [], "ALLOW", now=1000, ttl=10)
    with pytest.raises(token.TokenError, match="expired"):
        token.verify(t, tx(), [], now=1011)
    with pytest.raises(token.TokenError, match="bad_signature"):
        token.verify(t[:-1] + ("0" if t[-1] != "0" else "1"), tx(), [], now=1001)
    with pytest.raises(token.TokenError, match="missing_or_malformed"):
        token.verify(None, tx(), [])
    monkeypatch.delenv("TUNANCE_TOKEN_SECRET")
    with pytest.raises(token.TokenError, match="missing_key"):
        token.verify(t, tx(), [], now=1001)


def test_reviewer_sig():
    t = token.issue(tx(), [], "REVIEW")
    p = token.verify(t, tx(), [])
    sig = token.reviewer_sign(p, "U002")
    assert token.reviewer_verify(p, "U002", sig)
    assert not token.reviewer_verify(p, "U003", sig) and not token.reviewer_verify(p, "U002", None)


def test_audit_chain_and_tamper(tmp_path):
    s = get_session(get_engine(f"sqlite:///{tmp_path}/a.db"))
    for i in range(3):
        audit.append(s, {"i": i, "risk": 12.5})
    assert audit.verify(s) == (True, None)
    s.execute(update(AuditLog).where(AuditLog.seq == 2).values(payload={"i": 99, "risk": 12.5}))
    s.commit()
    assert audit.verify(s) == (False, 2)
