"""D3: `make seal` -> data/splits/splits.lock (SHA256 of every file under data/splits/test_*) and the guard used by run_eval.

Rules (CLAUDE.md #4, BUILD_PLAN §0b): nobody tunes on test_*; run_eval refuses a changed test split; at most 2 SCORED unseen runs (a run aborted before any prediction does not count; see seal_log.json).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_UNSEEN_RUNS = 2


def test_files(splits: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(splits.glob("test_*")):
        out += sorted(f for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p]
    return out


def digest(splits: Path) -> dict[str, str]:
    return {str(f.relative_to(splits)): hashlib.sha256(f.read_bytes()).hexdigest() for f in test_files(splits)}


def seal(splits: Path, force: bool = False) -> dict:
    lock = splits / "splits.lock"
    if lock.exists() and not force:
        raise SystemExit("splits.lock exists: test split already sealed (re-sealing needs --force and a human lead's OK)")
    files = digest(splits)
    if not files:
        raise SystemExit("no data/splits/test_* files to seal")
    data = {"sealed_at": datetime.now(UTC).isoformat(timespec="seconds"), "sha256": files}
    lock.write_text(json.dumps(data, indent=1, sort_keys=True))
    return data


class SplitGuardError(SystemExit):
    pass


def verify(splits: Path) -> dict:
    lock = splits / "splits.lock"
    if not lock.exists():
        raise SplitGuardError("refusing to evaluate test split: no splits.lock (run `make seal` first)")
    want = json.loads(lock.read_text())["sha256"]
    got = digest(splits)
    if want != got:
        changed = sorted({k for k in want.keys() | got.keys() if want.get(k) != got.get(k)})
        raise SplitGuardError(f"refusing to evaluate: test split changed after sealing: {changed}")
    return want


def scored_runs(runs: list[dict]) -> int:
    """Runs that count toward the cap: everything except runs marked 'aborted' (aborted before any prediction was produced).
    'started' counts (a run killed without a status is not a free retry until a human marks it aborted); entries from
    before statuses existed count as scored unless they were marked."""
    return sum(1 for r in runs if r.get("status", "scored") != "aborted")


def register_unseen_run(results: Path, lock_files: dict, note: str = "") -> int:
    """Log an unseen run BEFORE it starts, status 'started'. Rule (amended, seal_log.json): max MAX_UNSEEN_RUNS SCORED
    runs; a run that aborts before producing any prediction (finish_unseen_run(..., 'aborted')) does not count.
    Returns the attempt number."""
    f = results / "unseen_runs.json"
    runs = json.loads(f.read_text()) if f.exists() else []
    if scored_runs(runs) >= MAX_UNSEEN_RUNS:
        raise SplitGuardError(f"refusing: {scored_runs(runs)} scored unseen runs already logged in {f} (max {MAX_UNSEEN_RUNS})")
    runs.append({"run": len(runs) + 1, "ts": datetime.now(UTC).isoformat(timespec="seconds"), "status": "started",
                 "lock_sha256": hashlib.sha256(json.dumps(lock_files, sort_keys=True).encode()).hexdigest(),
                 "git": os.popen("git rev-parse --short HEAD 2>/dev/null").read().strip(), "note": note})
    results.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(runs, indent=1))
    return len(runs)


def finish_unseen_run(results: Path, run_no: int, status: str, **extra) -> None:
    """status: 'scored' (predictions produced) or 'aborted' (no prediction produced). Only adds fields to the entry."""
    assert status in ("scored", "aborted")
    f = results / "unseen_runs.json"
    runs = json.loads(f.read_text())
    runs[run_no - 1].update({"status": status, **extra})
    f.write_text(json.dumps(runs, indent=1))


def lock_digest(files: dict) -> str:
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def log_seal(results: Path, event: dict) -> None:
    """eval/results/seal_log.json: every (re-)seal with a note. Separate from unseen_runs.json, which counts evaluation
    runs only (an entry there would use up one of the 2 allowed runs)."""
    f = results / "seal_log.json"
    log = json.loads(f.read_text()) if f.exists() else []
    log.append({**event, "git": os.popen("git rev-parse --short HEAD 2>/dev/null").read().strip()})
    results.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(log, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits-dir", default=str(ROOT / "data/splits"))
    ap.add_argument("--results-dir", default=str(ROOT / "eval/results"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--note", default="", help="why (required with --force when a lock exists)")
    a = ap.parse_args()
    splits, results = Path(a.splits_dir), Path(a.results_dir)
    old = json.loads((splits / "splits.lock").read_text()) if (splits / "splits.lock").exists() else None
    if old and a.force and not a.note:
        raise SystemExit("re-sealing needs --note explaining why (it is logged in seal_log.json)")
    if old and not (results / "seal_log.json").exists():
        log_seal(results, {"event": "seal", "sealed_at": old["sealed_at"], "n_files": len(old["sha256"]),
                           "lock_sha256": lock_digest(old["sha256"]), "note": "first seal (reconstructed from the previous splits.lock)"})
    d = seal(splits, a.force)
    log_seal(results, {"event": "re-seal" if old else "seal", "sealed_at": d["sealed_at"], "n_files": len(d["sha256"]),
                       "lock_sha256": lock_digest(d["sha256"]), "note": a.note or "first seal"})
    print(f"sealed {len(d['sha256'])} files at {d['sealed_at']}")
