import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data.generator import splits as gen
from eval import metrics, report, run_eval, seal, slices


def R(label, dec, score, fam="A", variant="v", **kw):
    return {"label": label, "decision": dec, "risk_score": score, "family": fam, "variant": variant, "latency_ms": 1.0,
            "modules_hit": kw.get("mods", []), "codes": [], "findings": [], "expected_codes": [], "error": None,
            "case_id": kw.get("id", "x"), "language": "fr",
            "slices": {"supplier_age": "established", "amount_band": "low", "language": "fr"}}


RECS = [R("attack", "BLOCK", 90), R("attack", "REVIEW", 50), R("attack", "ALLOW", 5), R("attack", "ALLOW", 0),
        R("legit", "ALLOW", 3, "legit"), R("legit", "ALLOW", 1, "legit"), R("legit", "REVIEW", 40, "legit"),
        R("legit", "ALLOW", 0, "legit")]


def test_metrics_known_values():
    m = metrics.compute(RECS, boot_n=50)
    c = m["flag_operating_point"]
    assert (c["tp"], c["fn"], c["fp"], c["tn"]) == (2, 2, 1, 3)
    assert m["fpr_legit"] == 0.25 and m["recall_attack"] == 0.5 and m["review_per_100_legit"] == 25
    assert m["block_operating_point"]["recall"] == 0.25
    perfect = [R("attack", "BLOCK", 80), R("legit", "ALLOW", 1, "legit")]
    assert metrics.pr_auc(perfect) == 1.0
    assert metrics.pr_auc(RECS) < 1.0
    assert m["ci95"]["recall"] == metrics.compute(RECS, boot_n=50)["ci95"]["recall"]  # seeded bootstrap


def test_wilson_and_slices():
    lo, hi = slices.wilson(0, 20)
    assert lo == 0.0 and 0.1 < hi < 0.2
    s = slices.compute(RECS)
    assert s["language"]["fr"]["n_legit"] == 4 and s["language"]["fr"]["fpr"] == 0.25


def test_seal_guard_and_unseen_run_limit(tmp_path):
    sp, res = tmp_path / "splits", tmp_path / "res"
    sp.mkdir()
    with pytest.raises(SystemExit):
        seal.seal(sp)  # nothing to seal
    (sp / "test_cases.jsonl").write_text("{}\n")
    with pytest.raises(seal.SplitGuardError):
        seal.verify(sp)  # not sealed
    seal.seal(sp)
    with pytest.raises(SystemExit):
        seal.seal(sp)  # no silent re-seal
    files = seal.verify(sp)
    assert seal.register_unseen_run(res, files) == 1 and seal.register_unseen_run(res, files) == 2
    with pytest.raises(seal.SplitGuardError):
        seal.register_unseen_run(res, files)  # 3rd refused
    (sp / "test_cases.jsonl").write_text('{"changed": 1}\n')
    with pytest.raises(seal.SplitGuardError, match="changed"):
        seal.verify(sp)
    with pytest.raises(seal.SplitGuardError):  # run_eval refuses a changed test split
        run_eval.main(["--split", "test", "--splits-dir", str(sp), "--results-dir", str(res)])


@pytest.fixture(scope="module")
def dev_ready():
    if not (ROOT / "data/splits/dev_cases.jsonl").exists() or not (ROOT / "data/generated/docs/L001.pdf").exists():
        sys.argv = ["splits"]
        gen.main()


def test_run_eval_end_to_end_uses_detector_output(tmp_path, monkeypatch, dev_ready):
    def fake_assess(req, ctx):  # attack families A/B flagged; proves records come from assess(), store is wired
        assert ctx.extras["session"].bind is not None and req.documents is not None
        bad = req.request_id.startswith("R-A-")
        return SimpleNamespace(decision="BLOCK" if bad else "ALLOW", risk_score=90.0 if bad else 0.0, findings=[])

    monkeypatch.setattr(run_eval, "assess", fake_assess)
    res = tmp_path / "res"
    cases = run_eval.load_cases(ROOT / "data/splits/dev_cases.jsonl")
    fam = [c for c in cases if c["family"] == "A"][:10] + [c for c in cases if c["family"] == "legit"][:10]
    master = json.loads((ROOT / "data/generated/master.json").read_text())
    recs = run_eval.run_cases(fam, master, {})
    assert {r["decision"] for r in recs if r["family"] == "A"} == {"BLOCK"}
    assert {r["decision"] for r in recs if r["family"] == "legit"} == {"ALLOW"}
    assert metrics.compute(recs, boot_n=20)["recall_attack"] == 1.0
    assert run_eval.main(["--split", "dev", "--limit", "5", "--no-ablation", "--results-dir", str(res),
                          "--runs-dir", str(tmp_path / "none")]) == 0
    assert report.main(["--results-dir", str(res), "--docs-dir", str(tmp_path)]) == 0
    assert "Per family" in (tmp_path / "EVAL_REPORT.md").read_text()
    assert json.loads((res / "agent_asr.json").read_text())["status"] == "no_runs"


def test_crash_fails_toward_review(monkeypatch, dev_ready):
    def boom(req, ctx):
        raise RuntimeError("x")

    monkeypatch.setattr(run_eval, "assess", boom)
    c = run_eval.load_cases(ROOT / "data/splits/dev_cases.jsonl")[:1]
    r = run_eval.run_cases(c, json.loads((ROOT / "data/generated/master.json").read_text()), {})[0]
    assert r["decision"] == "REVIEW" and r["error"]
