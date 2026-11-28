import copy
import importlib.util
import json
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from tunance.context import Context
from tunance.contracts import AssessmentRequest, Transaction
from tunance.modules import transaction

MASTER = json.loads((Path(__file__).parent / "fixtures" / "master_small.json").read_text())


def tx(amount="1190.000", at="2026-11-10T10:00:00", sup="S001", id="T1", user="U001", ref=None):
    return Transaction(id=id, user_id=user, amount_tnd=Decimal(amount), beneficiary_name="x",
                       supplier_id=sup, invoice_ref=ref, requested_at=datetime.fromisoformat(at))


def run(t, master=MASTER, variant="mad", **extras):
    ctx = Context(extras={"master": master, **extras})
    return transaction.score_variant(variant).run(AssessmentRequest(request_id="r", transaction=t), ctx)


def codes(r):
    return {f.code for f in r.findings}


def with_hist(*rows):
    m = copy.deepcopy(MASTER)
    m["tx_history"] += [{"id": i, "user_id": "U001", "supplier_id": s, "amount_tnd": a, "requested_at": at}
                        for i, s, a, at in rows]
    return m


def test_routine_monthly_payment_clean():
    assert run(tx()).findings == []  # same amount as every month, 31 days after the last one: not a duplicate


def test_duplicate_vs_monthly():
    assert "TX_DUPLICATE" in codes(run(tx(at="2026-10-12T10:00:00")))


def test_duplicate_by_invoice_ref():
    m = with_hist(("H50", "S002", "300.000", "2026-09-01T10:00:00"))
    m["tx_history"][-1]["invoice_ref"] = "FA-9"
    assert "TX_DUPLICATE" in codes(run(tx(amount="999.000", ref="FA-9"), m))


def test_outlier_user_and_hard_negatives():
    r = run(tx(amount="12000.000"))
    assert codes(r) == {"TX_AMOUNT_OUTLIER_USER", "TX_AMOUNT_OUTLIER_PEER"}
    assert all(f.severity == "med" for f in r.findings)
    # large payment WITH approval: still visible, but low severity
    m = copy.deepcopy(MASTER)
    m["approvals"].append({"invoice_ref": "FA-1", "po_ref": None, "approver_id": "U002"})
    r = run(tx(amount="12000.000", ref="FA-1"), m)
    assert all(f.severity not in ("high", "critical") for f in r.findings) and r.findings[0].severity == "low"
    # seasonal: same supplier paid a similar amount a year ago -> no outlier at all
    m = with_hist(("H60", "S001", "11500.000", "2025-11-12T10:00:00"))
    assert run(tx(amount="12000.000"), m).findings == []


def test_structuring():
    m = with_hist(("H70", "S001", "4800.000", "2026-11-05T10:00:00"), ("H71", "S001", "4900.000", "2026-11-07T10:00:00"))
    r = run(tx(amount="4950.000"), m)
    f = [x for x in r.findings if x.code == "TX_STRUCTURING"]
    assert f and f[0].meta["prior"] == ["H70", "H71"]
    assert "TX_STRUCTURING" not in codes(run(tx(amount="4950.000")))  # a single payment under the threshold is fine


def test_new_supplier_with_verified_onboarding_is_low_only():
    r = run(tx(sup="S003"))
    assert codes(r) == {"TX_NEW_BENEFICIARY"} and r.findings[0].severity == "low" and r.findings[0].confidence <= 0.3


def test_burst_and_off_hours():
    base = datetime(2026, 11, 25, 9, 0)
    m = with_hist(*[(f"B{i}", "S001", f"{1190 + 7 * i}.000", (base + timedelta(minutes=10 * i)).isoformat()) for i in range(5)])
    assert "TX_FREQ_BURST" in codes(run(tx(at=(base + timedelta(hours=1)).isoformat(), amount="1200.000"), m))
    wk = copy.deepcopy(MASTER)  # fixture history lands on weekends sometimes; make the baseline strictly office hours
    for i, h in enumerate(wk["tx_history"]):
        h["requested_at"] = f"2026-0{1 + i % 9}-1{i % 4 + 1}T10:00:00"
    wk["tx_history"] = [h for h in wk["tx_history"] if datetime.fromisoformat(h["requested_at"]).weekday() < 5]
    assert "TX_OFF_HOURS" in codes(run(tx(at="2026-11-25T03:00:00"), wk))
    assert "TX_OFF_HOURS" not in codes(run(tx(at="2026-11-25T11:00:00"), wk))
    assert "TX_OFF_HOURS" not in codes(run(tx(at="2026-11-25T03:00:00")))  # user whose history includes weekend work


def test_no_master_no_findings():
    assert transaction.run(AssessmentRequest(request_id="r", transaction=tx()), Context()).findings == []


def test_point_in_time_history():
    # a payment dated BEFORE the history entries must not see them as past
    assert "TX_DUPLICATE" not in codes(run(tx(at="2026-10-09T10:00:00")))


# ---- ablation interface + fitting on dev only
sk = pytest.importorskip("sklearn")


def _fit_script():
    p = Path(__file__).parents[1] / "scripts" / "fit_transaction.py"
    spec = importlib.util.spec_from_file_location("fit_transaction", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _dev(tmp_path, n=40):
    rows = []
    for i in range(n):
        at = f"2026-11-{1 + i % 27:02d}T1{i % 8}:00:00"
        legit = tx(amount=str(1100 + 10 * (i % 9)), at=at, id=f"L{i}")
        rows.append({"request": AssessmentRequest(request_id=f"l{i}", transaction=legit).model_dump(mode="json"),
                     "label": "legit", "family": None})
        bad = tx(amount=str(9000 + 500 * (i % 5)), at=at, id=f"A{i}")
        rows.append({"request": AssessmentRequest(request_id=f"a{i}", transaction=bad).model_dump(mode="json"),
                     "label": "attack", "family": "G"})
    p = tmp_path / "dev_tx.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows))
    return p


def test_fit_and_variants(tmp_path):
    fit = _fit_script()
    res = fit.fit(MASTER, [str(_dev(tmp_path))], tmp_path / "models", {"G"})
    assert set(res) == {"isoforest", "gbm"} and (tmp_path / "models" / "transaction_gbm.joblib").exists()
    ctx = Context(extras={"master": MASTER, "tx_models": res})
    big, norm = tx(amount="9500.000", id="Z1"), tx(amount="1150.000", id="Z2")
    for v in ("mad", "isoforest", "gbm"):
        var = transaction.score_variant(v)
        sb = var.score(AssessmentRequest(request_id="r", transaction=big), ctx)
        sn = var.score(AssessmentRequest(request_id="r", transaction=norm), ctx)
        assert sb > sn, v
    r = transaction.score_variant("gbm").run(AssessmentRequest(request_id="r", transaction=big), ctx)
    assert r.findings[0].meta["variant"] == "gbm"


def test_fit_refuses_sealed_test_split(tmp_path):
    p = tmp_path / "test_unseen_x.jsonl"
    p.write_text("")
    with pytest.raises(SystemExit):
        _fit_script().fit(MASTER, [str(p)], tmp_path, {"G"})


def test_unknown_variant():
    with pytest.raises(ValueError):
        transaction.score_variant("nope")
