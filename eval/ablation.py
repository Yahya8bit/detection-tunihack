"""D3: ablation arms, done from OUTSIDE the detectors (no switch protocol needed):
 - rules_only / plus_learned / plus_learned_llm: findings are filtered by provenance before the engine decides
   (learned = meta.stage==2 or meta.kind=="learned"; llm = aggregate.is_llm or meta.stage==3).
 - tx_mad / tx_isoforest / tx_gbm: the `transaction` module is swapped for `score_variant(name)` (lane B). Needs
   models/transaction_<name>.joblib (scripts/fit_transaction.py); if absent the arm is reported UNAVAILABLE, not zero.
An arm that changes nothing shows n_changed_vs_full == 0 and the report says so."""
from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace

from eval import metrics
from tunance import modules
from tunance.engine import aggregate


def is_learned(f) -> bool:
    return f.meta.get("stage") == 2 or f.meta.get("kind") == "learned"


def is_llm(f) -> bool:
    return aggregate.is_llm(f) or f.meta.get("stage") == 3


ARMS = {
    "rules_only": {"keep": lambda f: not is_learned(f) and not is_llm(f)},
    "plus_learned": {"keep": lambda f: not is_llm(f)},
    "plus_learned_llm": {},
    "tx_mad": {"tx_variant": "mad"},
    "tx_isoforest": {"tx_variant": "isoforest"},
    "tx_gbm": {"tx_variant": "gbm"},
}


@contextmanager
def patched_transaction(variant: str | None):
    if variant is None:
        yield
        return
    from tunance.modules import transaction
    if not hasattr(transaction, "score_variant"):
        raise RuntimeError("transaction.score_variant missing (lane B not merged)")
    old = list(modules.ALL)
    v = transaction.score_variant(variant)
    modules.ALL[:] = [SimpleNamespace(MODULE="transaction", run=v.run) if m is transaction else m for m in old]
    try:
        yield
    finally:
        modules.ALL[:] = old


def summary(recs: list[dict], full: list[dict]) -> dict:
    c = metrics.confusion(recs)
    by_full = {r["case_id"]: r for r in full}
    legit = [r for r in recs if r["label"] == "legit"]
    return {"status": "ok", "recall": c["recall"], "fpr": c["fpr"], "f1": c["f1"], "pr_auc": metrics.pr_auc(recs),
            "review_per_100_legit": 100 * sum(1 for r in legit if r["decision"] == "REVIEW") / max(1, len(legit)),
            "n_changed_vs_full": sum(1 for r in recs if (r["decision"], r["risk_score"]) !=
                                     (by_full[r["case_id"]]["decision"], by_full[r["case_id"]]["risk_score"]))}


def compute(cases: list[dict], master: dict, full_recs: list[dict], run_cases) -> dict:
    out = {"full": summary(full_recs, full_recs), "arms": {}}
    for name, arm in ARMS.items():
        recs = run_cases(cases, master, arm)
        errs = [r for r in recs if r["error"] or "transaction" in r["module_errors"]]
        if name.startswith("tx_") and cases and len(errs) == len(recs):
            first = errs[0]
            out["arms"][name] = {"status": "unavailable",
                                 "reason": first["error"] or first["module_errors"]["transaction"]}
        else:
            out["arms"][name] = summary(recs, full_recs)
    return out
