"""Fit the learned ablation arms of the transaction module on DEV only (lane B3).

Usage: python scripts/fit_transaction.py [--master data/generated/master.json] [--dev 'data/splits/dev_*.jsonl']
                                         [--out models] [--positive-families B,G,I]
Dev line schema (lane D): {"request": <AssessmentRequest JSON>, "label": "legit"|"attack", "family": "A".."I"|null}
 - isoforest: unsupervised, fitted on legit dev rows; threshold = 95th percentile of their anomaly scores.
 - gbm: legit (0) vs attacks of --positive-families (1); other attack families are skipped (not transaction-detectable).
Refuses any path containing 'test_' (sealed split, CLAUDE.md rule 4).
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tunance.contracts import AssessmentRequest  # noqa: E402
from tunance.modules.transaction import FEATURES, features  # noqa: E402


def load_rows(master: dict, paths: list[str], positive: set[str]):
    X, y = [], []
    for p in paths:
        if "test_" in Path(p).name:
            raise SystemExit(f"refusing to read sealed test split: {p}")
        for line in Path(p).read_text().splitlines():
            r = json.loads(line)
            req = AssessmentRequest.model_validate(r["request"])
            if req.transaction is None:
                continue
            if r["label"] == "attack" and r.get("family") not in positive:
                y_val = None
            else:
                y_val = int(r["label"] == "attack")
            fx = features(req.transaction, master)
            X.append([fx[k] for k in FEATURES])
            y.append(y_val)
    return np.array(X, dtype=float), y


def fit(master: dict, dev_paths: list[str], out: Path, positive: set[str]) -> dict[str, dict]:
    from sklearn.ensemble import GradientBoostingClassifier, IsolationForest
    X, y = load_rows(master, dev_paths, positive)
    out.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(b"".join(Path(p).read_bytes() for p in sorted(dev_paths))).hexdigest()
    meta = {"features": FEATURES, "trained_on": sorted(dev_paths), "dev_sha256": digest}
    legit = X[[v == 0 for v in y]]
    res = {}
    iso = IsolationForest(n_estimators=200, random_state=0).fit(legit)
    thr = float(np.percentile(-iso.score_samples(legit), 95))
    res["isoforest"] = {"model": iso, "threshold": thr, "n_train": len(legit), **meta}
    keep = [i for i, v in enumerate(y) if v is not None]
    ys = np.array([y[i] for i in keep])
    if len(set(ys)) == 2:
        gbm = GradientBoostingClassifier(random_state=0).fit(X[keep], ys)
        res["gbm"] = {"model": gbm, "threshold": 0.5, "n_train": len(keep), **meta}
    else:
        print("gbm skipped: dev has no positive transaction-family attacks yet", file=sys.stderr)
    for name, b in res.items():
        joblib.dump(b, out / f"transaction_{name}.joblib")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--master", default="data/generated/master.json")
    ap.add_argument("--dev", default="data/splits/dev_*.jsonl")
    ap.add_argument("--out", default="models")
    ap.add_argument("--positive-families", default="B,G,I")
    a = ap.parse_args()
    paths = sorted(glob.glob(a.dev))
    if not paths:
        raise SystemExit(f"no dev files match {a.dev}")
    r = fit(json.loads(Path(a.master).read_text()), paths, Path(a.out), set(a.positive_families.split(",")))
    print({k: {"n_train": v["n_train"], "threshold": round(v["threshold"], 4)} for k, v in r.items()})
