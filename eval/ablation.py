"""D3: ablation arms. Detectors read the switches from ctx.extras (see HANDOFF): "learned" (stage-2 classifier),
"llm" (any LLM finding), "transaction_variant" (mad|isoforest|gbm). A switch a detector ignores shows up as
n_changed_vs_full == 0, and the report says so (no invented effect)."""
from __future__ import annotations

from eval import metrics

ARMS = {
    "rules_only": {"learned": False, "llm": False},
    "plus_learned": {"learned": True, "llm": False},
    "plus_learned_llm": {"learned": True, "llm": True},
    "tx_mad": {"learned": True, "transaction_variant": "mad"},
    "tx_isoforest": {"learned": True, "transaction_variant": "isoforest"},
    "tx_gbm": {"learned": True, "transaction_variant": "gbm"},
}


def summary(recs: list[dict], full: list[dict]) -> dict:
    c = metrics.confusion(recs)
    by_full = {r["case_id"]: r for r in full}
    return {"recall": c["recall"], "fpr": c["fpr"], "f1": c["f1"], "pr_auc": metrics.pr_auc(recs),
            "review_per_100_legit": 100 * sum(1 for r in recs if r["label"] == "legit" and r["decision"] == "REVIEW")
            / max(1, sum(1 for r in recs if r["label"] == "legit")),
            "n_changed_vs_full": sum(1 for r in recs if (r["decision"], r["risk_score"]) !=
                                     (by_full[r["case_id"]]["decision"], by_full[r["case_id"]]["risk_score"]))}


def compute(cases: list[dict], master: dict, full_recs: list[dict], run_cases) -> dict:
    out = {"full": summary(full_recs, full_recs), "arms": {}}
    for name, extras in ARMS.items():
        out["arms"][name] = {"extras": extras, **summary(run_cases(cases, master, extras), full_recs)}
    return out
