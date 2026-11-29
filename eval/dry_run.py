"""Dry run of a split: the exact store-seeding and request-building path of run_eval, WITHOUT the detector, WITHOUT scoring,
and WITHOUT registering an unseen run. Prints counts only (never case text, never row contents).

  python -m eval.dry_run --split test
"""
from __future__ import annotations

import argparse
import collections
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from eval import run_eval, seal


def dry_run(split: str, splits_dir: Path, master_path: Path) -> dict:
    if (splits_dir / "splits.lock").exists():
        seal.verify(splits_dir)  # read-only integrity check; does not register anything
    cases = run_eval.load_cases(splits_dir / f"{split}_cases.jsonl")
    master = run_eval.load_master(split, splits_dir, master_path)
    ok, errors = 0, collections.Counter()
    conflict_tables, n_conflicts, cases_with_conflict = collections.Counter(), 0, 0
    for c in cases:
        try:
            eng, sess = run_eval.make_store(master, c["overlay"])  # same call as run_cases
            conflicts = sess.info.get("overlay_conflicts", [])
            sess.close()
            eng.dispose()
            run_eval.build_request(c)  # validates the AssessmentRequest (incl. reading the PDFs)
            run_eval._merged(master, c["overlay"])  # the dict handed to the detectors
        except Exception as e:  # noqa: BLE001  counted by class only
            errors[type(e).__name__] += 1
            continue
        ok += 1
        n_conflicts += len(conflicts)
        cases_with_conflict += bool(conflicts)
        conflict_tables.update(x["table"] for x in conflicts)
    return {"split": split, "cases": len(cases), "seeded_ok": ok, "errors": dict(errors), "conflicts": n_conflicts,
            "cases_with_conflicts": cases_with_conflict, "conflict_tables": dict(conflict_tables)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--splits-dir", default=str(ROOT / "data/splits"))
    ap.add_argument("--master", default=str(ROOT / "data/generated/master.json"))
    a = ap.parse_args(argv)
    r = dry_run(a.split, Path(a.splits_dir), Path(a.master))
    print(f"dry run [{r['split']}]: cases {r['cases']} | seeded and validated OK {r['seeded_ok']} | errors {sum(r['errors'].values())} "
          f"{r['errors'] or ''} | conflicts {r['conflicts']} in {r['cases_with_conflicts']} cases, tables {r['conflict_tables'] or 'none'}")
    return 0 if not r["errors"] and not r["conflicts"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
