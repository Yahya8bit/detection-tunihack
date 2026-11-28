"""D3: `make seal` -> data/splits/splits.lock (SHA256 of every file under data/splits/test_*) and the guard used by run_eval.

Rules (CLAUDE.md #4, BUILD_PLAN §0b): nobody tunes on test_*; run_eval refuses a changed test split; at most 2 unseen runs.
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


def register_unseen_run(results: Path, lock_files: dict, note: str = "") -> int:
    """Log an unseen run BEFORE it starts (a crash still counts). Refuses the 3rd. Returns run number."""
    f = results / "unseen_runs.json"
    runs = json.loads(f.read_text()) if f.exists() else []
    if len(runs) >= MAX_UNSEEN_RUNS:
        raise SplitGuardError(f"refusing: {len(runs)} unseen runs already logged in {f} (max {MAX_UNSEEN_RUNS})")
    runs.append({"run": len(runs) + 1, "ts": datetime.now(UTC).isoformat(timespec="seconds"),
                 "lock_sha256": hashlib.sha256(json.dumps(lock_files, sort_keys=True).encode()).hexdigest(),
                 "git": os.popen("git rev-parse --short HEAD 2>/dev/null").read().strip(), "note": note})
    results.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(runs, indent=1))
    return len(runs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits-dir", default=str(ROOT / "data/splits"))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    d = seal(Path(a.splits_dir), a.force)
    print(f"sealed {len(d['sha256'])} files at {d['sealed_at']}")
