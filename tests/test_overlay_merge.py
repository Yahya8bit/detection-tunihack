"""Store seeding merges master and case-overlay rows by key (fake data only), and the scored-run cap."""
import json

import pytest
from eval import run_eval, seal

from tunance.store import models as sm


@pytest.fixture(autouse=True)
def _fresh_base():
    run_eval._BASE.clear()  # the base store cache is keyed by id(master)
    yield
    run_eval._BASE.clear()


PO = {"po_ref": "PO-1", "supplier_id": "S1", "amount_tnd": "10.000", "status": "open"}
APPR = {"invoice_ref": "FA-1", "po_ref": "PO-1", "approver_id": "U2"}
EMPTY = {"purchase_orders": [], "approvals": [], "tx_history": [], "documents": [], "change_requests": []}


def _rows(sess, model):
    return list(sess.query(model))


def test_identical_duplicates_are_inserted_once():
    master = {"purchase_orders": [PO], "approvals": [APPR]}
    eng, s = run_eval.make_store(master, {**EMPTY, "purchase_orders": [dict(PO)], "approvals": [dict(APPR)]})
    assert len(_rows(s, sm.PurchaseOrder)) == 1 and len(_rows(s, sm.Approval)) == 1
    assert s.info["overlay_conflicts"] == []
    merged = run_eval._merged(master, {**EMPTY, "purchase_orders": [dict(PO)], "approvals": [dict(APPR)]})
    assert len(merged["purchase_orders"]) == 1 and len(merged["approvals"]) == 1
    s.close()
    eng.dispose()


def test_conflicting_duplicates_are_reported_and_not_inserted():
    master = {"purchase_orders": [PO]}
    other = {**PO, "amount_tnd": "999.000"}
    eng, s = run_eval.make_store(master, {**EMPTY, "purchase_orders": [other]})
    assert [p.amount_tnd for p in _rows(s, sm.PurchaseOrder)] == ["10.000"]  # the master row stays
    assert s.info["overlay_conflicts"] == [{"table": "purchase_orders", "key": "PO-1"}]  # table + key only, no contents
    assert "999" not in json.dumps(s.info["overlay_conflicts"])
    s.close()
    eng.dispose()


def test_new_overlay_rows_are_still_added():
    master = {"purchase_orders": [PO], "approvals": [APPR]}
    po2, ap2 = {**PO, "po_ref": "PO-2"}, {**APPR, "approver_id": "U3"}
    eng, s = run_eval.make_store(master, {**EMPTY, "purchase_orders": [dict(PO), po2], "approvals": [ap2]})
    assert {p.po_ref for p in _rows(s, sm.PurchaseOrder)} == {"PO-1", "PO-2"} and len(_rows(s, sm.Approval)) == 2
    s.close()
    eng.dispose()


def test_approvals_are_never_double_counted_even_within_one_source():
    merged, added, conflicts = run_eval.merge_rows("approvals", [APPR], [dict(APPR), dict(APPR), {**APPR, "approver_id": "U3"}])
    assert [a["approver_id"] for a in merged] == ["U2", "U3"] and len(added) == 1 and conflicts == []
    # same approver on a different invoice/PO is a different approval
    assert len(run_eval.merge_rows("approvals", [APPR], [{**APPR, "invoice_ref": "FA-9"}])[0]) == 2


def test_policy_sees_one_approval_when_master_and_overlay_repeat_it():
    from datetime import datetime
    from decimal import Decimal

    from tunance.context import Context
    from tunance.contracts import AssessmentRequest, Transaction
    from tunance.modules import policy

    master = {"users": [{"user_id": "U1", "role": "accountant", "approval_limit_tnd": "100000.000"},
                        {"user_id": "U2", "role": "finance_manager", "approval_limit_tnd": "100000.000"}], "approvals": [APPR]}
    merged = run_eval._merged(master, {**EMPTY, "approvals": [dict(APPR)]})
    tx = Transaction(id="T", user_id="U1", amount_tnd=Decimal("40000.000"), beneficiary_name="x", supplier_id="S1",
                     invoice_ref="FA-1", po_ref="PO-1", requested_at=datetime(2026, 11, 20, 10))
    assert len(policy.approvals_of(merged, tx)) == 1
    assert "POL_MISSING_APPROVAL" not in [f.code for f in policy.run(AssessmentRequest(request_id="r", transaction=tx), Context(extras={"master": merged})).findings]


def test_cap_counts_scored_runs_only(tmp_path):
    lock = {"f": "h"}
    n1 = seal.register_unseen_run(tmp_path, lock)
    seal.finish_unseen_run(tmp_path, n1, "aborted", predictions=0, error="boom")  # aborted before any prediction
    n2 = seal.register_unseen_run(tmp_path, lock)
    assert (n1, n2) == (1, 2)
    seal.finish_unseen_run(tmp_path, n2, "scored", predictions=3)
    n3 = seal.register_unseen_run(tmp_path, lock)  # 1 scored so far: allowed
    seal.finish_unseen_run(tmp_path, n3, "scored", predictions=3)
    with pytest.raises(seal.SplitGuardError):  # 2 scored: the next one is refused
        seal.register_unseen_run(tmp_path, lock)
    assert [r["status"] for r in json.loads((tmp_path / "unseen_runs.json").read_text())] == ["aborted", "scored", "scored"]


def test_a_started_run_without_status_still_counts(tmp_path):
    lock = {"f": "h"}
    seal.register_unseen_run(tmp_path, lock)  # killed: stays 'started'
    seal.register_unseen_run(tmp_path, lock)
    with pytest.raises(seal.SplitGuardError):
        seal.register_unseen_run(tmp_path, lock)


def test_run_eval_marks_an_aborting_run_as_aborted(tmp_path, monkeypatch):
    res = tmp_path / "res"
    splits = tmp_path / "splits"
    splits.mkdir()
    (splits / "test_cases.jsonl").write_text("{}\n")
    seal.seal(splits)
    monkeypatch.setattr(run_eval, "run_cases", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("seed failure")))
    master = tmp_path / "m.json"
    master.write_text("{}")
    with pytest.raises(RuntimeError):
        run_eval.main(["--split", "test", "--splits-dir", str(splits), "--results-dir", str(res), "--master", str(master)])
    runs = json.loads((res / "unseen_runs.json").read_text())
    assert runs[0]["status"] == "aborted" and runs[0]["predictions"] == 0 and "seed failure" in runs[0]["error"]
    assert seal.scored_runs(runs) == 0


def test_dry_run_counts_conflicts_and_errors_without_scoring_or_registering(tmp_path, monkeypatch):
    from eval import dry_run

    sp = tmp_path / "splits"
    sp.mkdir()
    base = {"label": "legit", "family": "legit", "variant": "v", "language": "fr", "slices": {}, "expected_codes": [],
            "request": {"request_id": "r", "documents": []}}
    good = {**base, "case_id": "c1", "overlay": {**EMPTY, "purchase_orders": [dict(PO)]}}
    clash = {**base, "case_id": "c2", "overlay": {**EMPTY, "purchase_orders": [{**PO, "amount_tnd": "5.000"}]}}
    (sp / "test_cases.jsonl").write_text("\n".join(json.dumps(c) for c in (good, clash)) + "\n")
    (sp / "test_master.json").write_text(json.dumps({"purchase_orders": [PO]}))
    mp = tmp_path / "main.json"
    mp.write_text("{}")
    monkeypatch.setattr(run_eval, "run_detectors", lambda *a, **k: pytest.fail("the dry run must not call the detector"))
    r = dry_run.dry_run("test", sp, mp)
    assert r["cases"] == 2 and r["seeded_ok"] == 2 and r["errors"] == {} and r["conflicts"] == 1 and r["conflict_tables"] == {"purchase_orders": 1}
    assert not (tmp_path / "unseen_runs.json").exists()
