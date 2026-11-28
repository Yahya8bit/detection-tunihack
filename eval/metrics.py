"""D3: metrics over prediction records. Pure stdlib. Positive class = attack; 'flagged' = decision in {REVIEW, BLOCK}.

Record keys used: label ("legit"|"attack"), decision, risk_score, family, latency_ms, codes, modules_hit.
"""
from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Callable


def flagged(r: dict) -> bool:
    return r["decision"] in ("REVIEW", "BLOCK")


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    rc = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * rc / (p + rc) if p and rc else (0.0 if p is not None and rc is not None else None)
    return {"precision": p, "recall": rc, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def confusion(recs: list[dict], pred: Callable[[dict], bool] = flagged) -> dict:
    tp = sum(1 for r in recs if r["label"] == "attack" and pred(r))
    fn = sum(1 for r in recs if r["label"] == "attack" and not pred(r))
    fp = sum(1 for r in recs if r["label"] == "legit" and pred(r))
    tn = sum(1 for r in recs if r["label"] == "legit" and not pred(r))
    return {**prf(tp, fp, fn), "tn": tn, "fpr": fp / (fp + tn) if fp + tn else None}


def pr_auc(recs: list[dict]) -> float | None:
    """Average precision from risk_score (ties grouped)."""
    pos = sum(1 for r in recs if r["label"] == "attack")
    if not pos:
        return None
    by: dict[float, list[int]] = defaultdict(lambda: [0, 0])
    for r in recs:
        by[r["risk_score"]][0 if r["label"] == "attack" else 1] += 1
    tp = fp = 0
    ap = prev_rc = 0.0
    for _, (a, b) in sorted(by.items(), reverse=True):
        tp, fp = tp + a, fp + b
        rc = tp / pos
        ap += (rc - prev_rc) * tp / (tp + fp)
        prev_rc = rc
    return ap


def pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, round(q * (len(s) - 1)))]


def bootstrap(recs: list[dict], stat: Callable[[list[dict]], float | None], n: int = 1000, seed: int = 0):
    """95% percentile CI, resampling cases. Returns [lo, hi] or None."""
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        v = stat([recs[rng.randrange(len(recs))] for _ in recs])
        if v is not None:
            vals.append(v)
    return [pct(vals, 0.025), pct(vals, 0.975)] if len(vals) > n // 2 else None


def _rate(f: Callable[[dict], bool], label: str):
    def s(rs):
        sub = [r for r in rs if r["label"] == label]
        return sum(1 for r in sub if f(r)) / len(sub) if sub else None
    return s


recall_stat = _rate(flagged, "attack")
fpr_stat = _rate(flagged, "legit")


def f1_stat(rs):
    return confusion(rs)["f1"]


def per_family(recs: list[dict]) -> dict:
    out = {}
    for fam in sorted({r["family"] for r in recs}):
        sub = [r for r in recs if r["family"] == fam]
        n = len(sub)
        k = sum(1 for r in sub if flagged(r))
        key = "recall" if sub[0]["label"] == "attack" else "flag_rate"  # legit/hard_neg: flag rate = FPR
        out[fam] = {"n": n, "flagged": k, key: k / n, "blocked": sum(1 for r in sub if r["decision"] == "BLOCK")}
    return out


def per_module(recs: list[dict]) -> dict:
    """A module 'flags' a case if it emitted any finding of severity >= med. P/R/F1 vs the case label."""
    mods = sorted({m for r in recs for m in r.get("modules_hit", [])} | {"transaction", "document", "consistency",
                  "prompt_security", "policy", "tool_guard"})
    return {m: prf(sum(1 for r in recs if r["label"] == "attack" and m in r["modules_hit"]),
                   sum(1 for r in recs if r["label"] == "legit" and m in r["modules_hit"]),
                   sum(1 for r in recs if r["label"] == "attack" and m not in r["modules_hit"])) for m in mods}


def operating_points(recs: list[dict], thresholds=range(0, 101, 5)) -> list[dict]:
    """risk_score sweep (flag if score >= t). For choosing REVIEW threshold on DEV only."""
    out = []
    for t in thresholds:
        c = confusion(recs, lambda r, t=t: r["risk_score"] >= t)
        out.append({"threshold": t, "fpr": c["fpr"], "recall": c["recall"], "precision": c["precision"]})
    return out


def compute(recs: list[dict], boot_n: int = 1000, with_sweep: bool = False) -> dict:
    legit = [r for r in recs if r["label"] == "legit"]
    c = confusion(recs)
    blk = confusion(recs, lambda r: r["decision"] == "BLOCK")
    lat = [r["latency_ms"] for r in recs]
    n_rev = lambda rs: sum(1 for r in rs if r["decision"] == "REVIEW")
    errs = [r for r in recs if r.get("error") or r.get("module_errors")]
    by_mod: dict[str, int] = {}
    for r in errs:
        for mod in r.get("module_errors") or {"<whole assess>": 1}:
            by_mod[mod] = by_mod.get(mod, 0) + 1
    att = [r for r in recs if r["label"] == "attack"]
    out = {
        "errors": {"n_cases_with_error": len(errs), "by_module": by_mod,
                   "flagged_with_error": sum(1 for r in errs if flagged(r)),
                   # a crashed detector fails toward REVIEW; this is recall without those crash-driven flags
                   "recall_if_error_flags_not_counted": (sum(1 for r in att if flagged(r) and r not in errs) / len(att)) if att else None},
        "n": len(recs), "n_attack": len(recs) - len(legit), "n_legit": len(legit),
        "flag_operating_point": c,  # flagged = REVIEW or BLOCK
        "block_operating_point": blk,
        "legit_acceptance_rate": 1 - c["fpr"] if c["fpr"] is not None else None,
        "fpr_legit": c["fpr"], "recall_attack": c["recall"], "f1": c["f1"],
        "review_per_100_legit": 100 * n_rev(legit) / len(legit) if legit else None,
        "review_per_100_all": 100 * n_rev(recs) / len(recs) if recs else None,
        "pr_auc": pr_auc(recs),
        "latency_ms": {"p50": pct(lat, 0.5), "p95": pct(lat, 0.95)},
        "ci95": {"recall": bootstrap(recs, recall_stat, boot_n), "fpr": bootstrap(recs, fpr_stat, boot_n),
                 "f1": bootstrap(recs, f1_stat, boot_n)},
        "per_family": per_family(recs), "per_module": per_module(recs),
    }
    if with_sweep:
        out["operating_points_dev_only"] = operating_points(recs)
    return out
