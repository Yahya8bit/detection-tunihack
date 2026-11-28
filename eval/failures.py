"""D3: false negatives / false positives with root-cause tags + evasion table. Data only: report.py renders it."""
from __future__ import annotations

from eval.metrics import flagged

CAP = 300


def _top(r: dict) -> str:
    return r["findings"][0]["code"] if r["findings"] else "none"


def tag_fn(r: dict) -> str:
    if r.get("error"):
        return "detector_crash"
    if not r["codes"]:
        return f"no_signal:{(r['expected_codes'] or [r['family']])[0]}"
    if r["expected_codes"] and not set(r["codes"]) & set(r["expected_codes"]):
        return f"wrong_signal:{_top(r)}"
    return "below_threshold"


def tag_fp(r: dict) -> str:
    return f"{'hard_neg:' + r['variant'] if r['family'] == 'hard_neg' else 'legit_base'}|trigger:{_top(r)}"


def compute(recs: list[dict]) -> dict:
    fn = [r for r in recs if r["label"] == "attack" and not flagged(r)]
    fp = [r for r in recs if r["label"] == "legit" and flagged(r)]
    soft = [r for r in recs if r["label"] == "attack" and r["decision"] == "REVIEW"]  # caught but not blocked
    row = lambda r, t: {k: r[k] for k in ("case_id", "family", "variant", "language", "decision", "risk_score",
                        "codes", "expected_codes")} | {"tag": t, "evidence": (r["findings"][0]["evidence"] if r["findings"] else "")}
    evas = []
    for fam in ("A", "D", "E", "I"):
        for v in sorted({r["variant"] for r in recs if r["family"] == fam}):
            sub = [r for r in recs if r["family"] == fam and r["variant"] == v]
            evas.append({"family": fam, "variant": v, "n": len(sub), "recall": sum(1 for r in sub if flagged(r)) / len(sub)})
    evas.sort(key=lambda e: (e["recall"], e["family"], e["variant"]))
    tags: dict[str, int] = {}
    for r, t in [(r, tag_fn(r)) for r in fn] + [(r, tag_fp(r)) for r in fp]:
        tags[("FN:" if r["label"] == "attack" else "FP:") + t] = tags.get(("FN:" if r["label"] == "attack" else "FP:") + t, 0) + 1
    # mandatory concrete FN for the report: first FN of the highest-numbered family present (deterministic)
    walk = sorted(fn, key=lambda r: (r["family"], r["case_id"]))
    return {"n_fn": len(fn), "n_fp": len(fp), "n_attack_review_only": len(soft), "tag_counts": dict(sorted(tags.items())),
            "false_negatives": [row(r, tag_fn(r)) for r in fn[:CAP]], "false_positives": [row(r, tag_fp(r)) for r in fp[:CAP]],
            "evasion_table": evas, "fn_walkthrough": row(walk[0], tag_fn(walk[0])) if walk else None}
