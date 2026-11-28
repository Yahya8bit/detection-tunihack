"""D3: fairness slices. FPR and REVIEW rate on LEGIT cases by supplier age, amount band, language (incl. Arabizi);
recall on attacks by the same slices. Counts always included (small n = wide uncertainty; we add Wilson 95% CIs)."""
from __future__ import annotations

import math

from .metrics import flagged

SLICES = ["supplier_age", "amount_band", "language", "initiator_role"]


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def compute(recs: list[dict]) -> dict:
    out: dict = {}
    for s in SLICES:
        out[s] = {}
        for v in sorted({r["slices"].get(s, "?") for r in recs}):
            lg = [r for r in recs if r["label"] == "legit" and r["slices"].get(s, "?") == v]
            at = [r for r in recs if r["label"] == "attack" and r["slices"].get(s, "?") == v]
            kf, kr = sum(1 for r in lg if flagged(r)), sum(1 for r in lg if r["decision"] == "REVIEW")
            ka = sum(1 for r in at if flagged(r))
            out[s][v] = {"n_legit": len(lg), "fpr": kf / len(lg) if lg else None, "fpr_ci95": wilson(kf, len(lg)),
                         "review_rate": kr / len(lg) if lg else None, "block_rate": sum(1 for r in lg if r["decision"] == "BLOCK") / len(lg) if lg else None,
                         "n_attack": len(at), "recall": ka / len(at) if at else None, "recall_ci95": wilson(ka, len(at))}
    # hard negatives by kind (what looks suspicious but is legitimate)
    hn = {}
    for v in sorted({r["variant"] for r in recs if r["family"] == "hard_neg"}):
        sub = [r for r in recs if r["family"] == "hard_neg" and r["variant"] == v]
        k = sum(1 for r in sub if flagged(r))
        hn[v] = {"n": len(sub), "fpr": k / len(sub), "fpr_ci95": wilson(k, len(sub))}
    out["hard_negative_kind"] = hn
    return out
