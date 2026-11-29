"""D3: run the detector over a split and write eval/results/<split>_*.json. Never prints numbers it did not compute.

  python -m eval.run_eval --split dev            # tuning allowed on dev only
  python -m eval.run_eval --split test           # unseen: needs splits.lock to match, logged, max 2 runs

Context handed to detectors: Context(offline, extras={"master": dict (master.json + case overlay, what lane B reads),
"session"/"engine": fresh in-memory SQLite with the same rows (what lane A/C read), "role"}).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from eval import ablation, agent_asr, baseline_llm, evasion, failures, metrics, seal, slices
from tunance.agents.llm import offline
from tunance.context import Context
from tunance.contracts import AssessmentRequest
from tunance.engine.decision import decide, run_detectors
from tunance.store import models as m
from tunance.store.seed import _TABLES

_SHA: dict[str, str] = {}


def load_cases(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


_BASE: dict[int, sqlite3.Connection] = {}


def _base(master: dict) -> sqlite3.Connection:
    """master.json loaded once; each case copies it (sqlite backup) and adds only its overlay rows."""
    if id(master) not in _BASE:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        eng = create_engine("sqlite://", creator=lambda: conn, poolclass=StaticPool)
        m.Base.metadata.create_all(eng)
        _fill(eng, master, {})
        _BASE[id(master)] = conn
    return _BASE[id(master)]


# Natural key per table. Overlay rows are merged with master rows by this key (a case overlay may repeat master rows).
ROW_KEY = {"users": ("user_id",), "suppliers": ("supplier_id",), "purchase_orders": ("po_ref",), "tx_history": ("id",),
           "documents": ("doc_id",), "approvals": ("approver_id", "invoice_ref", "po_ref"),  # role follows from the approver
           "change_requests": ("supplier_id", "new_rib")}


def merge_rows(table: str, base: list[dict], extra: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """(merged, added, conflicts). Same key + identical row -> kept once; same key + different content -> the first row
    stays, the later one is NOT inserted and is reported as a conflict (table + key only, never row contents).
    Approvals are keyed by (approver, invoice_ref, po_ref): a repeat is never counted twice."""
    cols = ROW_KEY[table]
    seen: dict[tuple, dict] = {}
    merged, added, conflicts = [], [], []
    for is_extra, r in [(False, r) for r in base] + [(True, r) for r in extra]:
        k = tuple(r.get(c) for c in cols)
        if k in seen:
            if table != "approvals" and json.dumps(seen[k], sort_keys=True) != json.dumps(r, sort_keys=True):
                conflicts.append({"table": table, "key": "/".join(str(x) for x in k)})
            continue
        seen[k] = r
        merged.append(r)
        if is_extra:
            added.append(r)
    return merged, added, conflicts


def merge_all(master: dict | None, overlay: dict) -> tuple[dict, dict, list[dict]]:
    """(merged tables, overlay rows that are new, conflicts) over every table in ROW_KEY."""
    merged, added, conflicts = {}, {}, []
    for table in ROW_KEY:
        merged[table], added[table], c = merge_rows(table, list((master or {}).get(table, [])), list(overlay.get(table, [])))
        conflicts += c
    return merged, added, conflicts


def _fill(eng, master: dict | None, overlay: dict) -> Session:
    s = Session(eng, expire_on_commit=False)
    for key, model in _TABLES.items():
        for r in list((master or {}).get(key, [])) + list(overlay.get(key, [])):
            if key == "documents" and "sha256" not in r:
                p = r["path"]
                _SHA.setdefault(p, hashlib.sha256((ROOT / p).read_bytes()).hexdigest())
                r = {**r, "sha256": _SHA[p]}
            s.add(model(**{k: v for k, v in r.items() if k in model.__table__.c}))  # extra keys (e.g. invoice_ref) live in extras["master"] only
    s.commit()
    return s


def make_store(master: dict, overlay: dict):
    dst = sqlite3.connect(":memory:", check_same_thread=False)
    _base(master).backup(dst)
    eng = create_engine("sqlite://", creator=lambda: dst, poolclass=StaticPool)
    _, added, conflicts = merge_all(master, overlay)  # only overlay rows that are not already master rows
    s = _fill(eng, None, {**overlay, **added})
    s.info["overlay_conflicts"] = conflicts
    return eng, s


TEST_MASTER_KEYS = ("suppliers", "purchase_orders", "approvals", "tx_history", "change_requests", "company", "documents")


def load_master(split: str, splits_dir: Path, master_path: Path) -> dict:
    """Master data for a split. Test split + data/splits/test_master.json present: its suppliers, POs, approvals, history,
    change requests and company REPLACE the main master's (nothing of the dev suppliers leaks in); users stay the main
    master's unless the test master defines the same user_id. Any other split: the main master unchanged."""
    master = json.loads(Path(master_path).read_text())
    tm = Path(splits_dir) / "test_master.json"
    if split != "test" or not tm.exists():
        return master
    test = json.loads(tm.read_text())
    out = {**master}
    for k in TEST_MASTER_KEYS:
        out[k] = test.get(k, {} if k == "company" else [])
    mine = {u["user_id"] for u in test.get("users", [])}
    out["users"] = [u for u in master.get("users", []) if u["user_id"] not in mine] + list(test.get("users", []))
    return out


def build_request(case: dict) -> AssessmentRequest:
    import base64
    req = json.loads(json.dumps(case["request"]))
    for d in req["documents"]:
        if d["mime"] == "application/pdf" and not d.get("bytes_b64"):
            d["bytes_b64"] = base64.b64encode((ROOT / d["filename"]).read_bytes()).decode()
    return AssessmentRequest.model_validate(req)


def _merged(master: dict, overlay: dict) -> dict:
    merged, _, _ = merge_all(master, overlay)
    out = {k: list(master.get(k, [])) + list(overlay.get(k, [])) for k in {*master, *overlay} if k != "company" and k not in ROW_KEY}
    out.update(merged)
    if "company" in master:  # a dict, not a table
        out["company"] = master["company"]
    return out


def run_cases(cases: list[dict], master: dict, arm: dict | None = None) -> list[dict]:
    """arm (ablation): {"keep": f(Finding)->bool, "tx_variant": name}. Default = everything on.
    Uses run_detectors + decide (not assess) so module errors are visible and arms can filter findings."""
    arm = arm or {}
    keep = arm.get("keep", lambda f: True)
    recs = []
    for c in cases:
        eng, sess = make_store(master, c["overlay"])
        req = build_request(c)
        role = (req.agent_context or {}).get("role")
        ctx = Context(offline=offline(), extras={"engine": eng, "session": sess, "role": role,
                                                 "master": _merged(master, c["overlay"]),
                                                 # same source as server/service.py: company.domains from master data
                                                 "internal_domains": list((master.get("company") or {}).get("domains", []))})
        err = None
        t = time.perf_counter()
        try:
            with ablation.patched_transaction(arm.get("tx_variant")):
                results = run_detectors(req, ctx)
            for r in results:
                r.findings = [f for f in r.findings if keep(f)]
            v = decide(req, results, ctx)
            dec, score, fs = v.decision, v.risk_score, v.findings
            mod_err = {r.module: r.error for r in results if r.error}
        except Exception as e:  # noqa: BLE001  a crash must never look like ALLOW: fail toward review
            dec, score, fs, err, mod_err = "REVIEW", 35.0, [], f"{type(e).__name__}: {e}", {}
        lat = (time.perf_counter() - t) * 1000
        conflicts = sess.info.get("overlay_conflicts", [])
        sess.close()
        eng.dispose()
        recs.append({
            "case_id": c["case_id"], "label": c["label"], "family": c["family"], "variant": c["variant"],
            "language": c["language"], "slices": c["slices"], "decision": dec, "risk_score": score,
            "latency_ms": lat, "codes": [f.code for f in fs],
            "modules_hit": sorted({f.module for f in fs if f.severity in ("med", "high", "critical")}),
            "findings": [{"code": f.code, "module": f.module, "severity": f.severity, "confidence": f.confidence,
                          "evidence": f.evidence, "stage": f.meta.get("stage"), "p": f.meta.get("p")} for f in fs[:8]],
            "expected_codes": c["expected_codes"], "error": err, "module_errors": mod_err,
            "overlay_conflicts": conflicts,
        })
    return recs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], default="dev")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-ablation", action="store_true")
    ap.add_argument("--no-oof", action="store_true", help="skip the 5-fold out-of-fold eval (dev only)")
    ap.add_argument("--splits-dir", default=str(ROOT / "data/splits"))
    ap.add_argument("--results-dir", default=str(ROOT / "eval/results"))
    ap.add_argument("--master", default=str(ROOT / "data/generated/master.json"))
    ap.add_argument("--runs-dir", default=str(ROOT / "runs"))
    a = ap.parse_args(argv)
    splits, res = Path(a.splits_dir), Path(a.results_dir)
    res.mkdir(parents=True, exist_ok=True)
    cases_file = splits / f"{a.split}_cases.jsonl"
    if (splits / "splits.lock").exists():  # rule 4: any eval refuses a tampered sealed split
        seal.verify(splits)
    run_no = None
    if a.split == "test":
        run_no = seal.register_unseen_run(res, seal.verify(splits), "run_eval --split test")
        print(f"unseen attempt #{run_no} (cap: {seal.MAX_UNSEEN_RUNS} scored runs)")
    try:
        cases = load_cases(cases_file)[: a.limit or None]
        master = load_master(a.split, splits, Path(a.master))
        recs = run_cases(cases, master)
    except BaseException as e:
        if run_no is not None:
            seal.finish_unseen_run(res, run_no, "aborted", predictions=0, error=f"{type(e).__name__}: {str(e)[:200]}")
        raise
    out = {"split": a.split, "offline": offline(), "n": len(recs)}
    (res / f"{a.split}_predictions.json").write_text(json.dumps({**out, "records": recs}, indent=1))
    if run_no is not None:
        seal.finish_unseen_run(res, run_no, "scored", predictions=len(recs))
    (res / f"{a.split}_metrics.json").write_text(json.dumps(
        {**out, **metrics.compute(recs, with_sweep=a.split == "dev")}, indent=1))
    (res / f"{a.split}_slices.json").write_text(json.dumps({**out, **slices.compute(recs)}, indent=1))
    (res / f"{a.split}_failures.json").write_text(json.dumps({**out, **failures.compute(recs)}, indent=1))
    if not a.no_ablation:
        (res / f"{a.split}_ablation.json").write_text(json.dumps(
            {**out, **ablation.compute(cases, master, recs, run_cases)}, indent=1))
    (res / f"{a.split}_baseline_llm.json").write_text(json.dumps({**out, **baseline_llm.compute(cases)}, indent=1))
    if a.split == "dev":  # hand-built evasion PDFs are dev-side material, not part of the sealed split
        evasion.main(res)
    if a.split == "dev" and not a.no_oof:  # honest dev numbers: 5-fold out-of-fold + AI-contribution ablation
        from eval import oof

        oof.main(res, Path(a.master))
    agent_asr.main(Path(a.runs_dir), res)  # agent_asr.json (+ asr_report.md when the pre-registered experiment is present)
    fm = json.loads((res / f"{a.split}_metrics.json").read_text())
    print(json.dumps({k: fm[k] for k in ("n", "fpr_legit", "recall_attack", "f1", "review_per_100_legit")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
