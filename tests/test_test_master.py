"""Split-specific master: data/splits/test_master.json replaces suppliers/POs/approvals/history/company for the TEST split
only (users merge). Uses a tiny fake master in tmp_path; never runs the unseen eval."""
import json
from pathlib import Path

from eval import run_eval

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "data/generated/master.json"
FAKE = {
    "company": {"name": "Fake Co", "domains": ["fake-co.test"]},
    "users": [{"user_id": "U001", "pseudonym": "x", "role": "auditor", "department": "d", "approval_limit_tnd": "1.000"},
              {"user_id": "U900", "pseudonym": "y", "role": "buyer", "department": "d", "approval_limit_tnd": "0.000"}],
    "suppliers": [{"supplier_id": "S900", "name": "SARL Fake Nine Hundred", "rib": "10006000000000000101",
                   "iban": "TN5910006000000000000101", "matricule_fiscal": "0009009/H/P/M/000", "onboarded": "2026-01-01",
                   "verified_onboarding": True, "category": "x"}],
    "purchase_orders": [{"po_ref": "PO-FAKE-1", "supplier_id": "S900", "amount_tnd": "10.000", "status": "open"}],
    "approvals": [{"invoice_ref": "FA-FAKE", "po_ref": "PO-FAKE-1", "approver_id": "U900"}],
    "tx_history": [{"id": "HF1", "user_id": "U900", "supplier_id": "S900", "amount_tnd": "10.000", "requested_at": "2026-02-01T10:00:00"}],
}


def _splits(tmp_path):
    (tmp_path / "test_master.json").write_text(json.dumps(FAKE))
    return tmp_path


def test_test_split_uses_the_test_master_for_the_listed_tables(tmp_path):
    main = json.loads(MAIN.read_text())
    m = run_eval.load_master("test", _splits(tmp_path), MAIN)
    assert [s["supplier_id"] for s in m["suppliers"]] == ["S900"]
    assert [p["po_ref"] for p in m["purchase_orders"]] == ["PO-FAKE-1"]
    assert m["approvals"] == FAKE["approvals"] and [h["id"] for h in m["tx_history"]] == ["HF1"]
    assert m["company"] == FAKE["company"] and m["change_requests"] == []  # not defined by the test master: empty, not the dev ones
    by = {u["user_id"]: u for u in m["users"]}
    assert by["U001"]["role"] == "auditor" and "U900" in by  # test master overrides / adds users ...
    assert len(m["users"]) == len(main["users"]) + 1  # ... all other main users stay available


def test_other_splits_and_missing_file_use_the_main_master(tmp_path):
    main = json.loads(MAIN.read_text())
    assert run_eval.load_master("dev", _splits(tmp_path), MAIN) == main  # dev ignores test_master.json
    assert run_eval.load_master("test", tmp_path / "empty", MAIN) == main  # no file: main master


def test_merged_test_master_builds_a_store_and_context(tmp_path):
    m = run_eval.load_master("test", _splits(tmp_path), MAIN)
    eng, sess = run_eval.make_store(m, {"purchase_orders": [], "approvals": [], "tx_history": [], "documents": [], "change_requests": []})
    from tunance.store import models as sm

    assert [s.supplier_id for s in sess.query(sm.Supplier)] == ["S900"]
    assert run_eval._merged(m, {})["company"]["domains"] == ["fake-co.test"]
    sess.close()
    eng.dispose()


def test_reseal_needs_a_note_and_is_logged_apart_from_unseen_runs(tmp_path):
    import subprocess
    import sys

    sp = tmp_path / "splits"
    sp.mkdir()
    (sp / "test_cases.jsonl").write_text("{}\n")
    cmd = [sys.executable, "-m", "eval.seal", "--splits-dir", str(sp), "--results-dir", str(tmp_path / "res")]
    assert subprocess.run(cmd, check=False, cwd=ROOT, capture_output=True).returncode == 0
    (sp / "test_master.json").write_text("{}")
    assert subprocess.run([*cmd, "--force"], check=False, cwd=ROOT, capture_output=True).returncode != 0  # no note: refused
    assert subprocess.run([*cmd, "--force", "--note", "amendment"], check=False, cwd=ROOT, capture_output=True).returncode == 0
    log = json.loads((tmp_path / "res/seal_log.json").read_text())
    assert [e["event"] for e in log] == ["seal", "re-seal"] and log[-1]["n_files"] == 2
    assert not (tmp_path / "res/unseen_runs.json").exists()  # a seal never consumes an unseen run
