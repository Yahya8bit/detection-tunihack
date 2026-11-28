"""5-fold out-of-fold (OOF) dev evaluation + AI-contribution ablation. DEV data only (never reads test_*).

Why: the committed classifier threshold and hard-negative letters were chosen on dev, and the injection corpus shares
templates with the dev cases (every held-out injected text has a near-duplicate, cosine >= 0.95, in the training corpus).
In-sample dev numbers are therefore optimistic. Here every dev case is scored by a model that never saw it.

Protocol (fixed before looking at results):
  * Folds: dev CASES are grouped (family+variant; family E by language; legit by supplier; the RIB-letter hard negatives
    `rib_change_verified` + `rib_letter_pdf` form one group) and groups are assigned greedily to the 5 smallest folds.
  * Per fold: the injection classifier is retrained with the SAME procedure as scripts/train_injection.py (`fit`: C
    tuned on a group-wise validation split, threshold = lowest t >= 0.5 with <= 2% legit FPR) on the training folds only:
      - corpus rows (template corpus + dev_injection*.jsonl) minus the finance-letter rows if the fold holds the letters
        group, minus every row whose e5 cosine to a held-out case's injected text / prompt is >= TAU (near-duplicate);
      - calibration documents (legit and injected PDFs) from the training folds' cases only.
  * The fold's model scores the held-out fold through the real offline pipeline (run_detectors + decide).
  * The only fitted component of the deployed pipeline is this classifier (transaction module = MAD + rules, no fitted
    parameters; the isoforest / gbm ablation arms need models/transaction_*.joblib and are reported unavailable).
  * Not removable: the stage-1 lexicon and the rules were written by humans while looking at dev.

Outputs: eval/results/folds.json, dev_oof_{predictions,metrics,slices,failures}.json, ablation_ai.json.
  python -m eval.oof
"""
from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT)]

import train_injection as T

from eval import ablation, evasion, failures, metrics, slices
from eval.run_eval import load_cases, run_cases
from tunance.agents import injection_clf
from tunance.agents.llm import offline

K = 5
TAU = 0.95  # e5 cosine at/above which a training row counts as a near-duplicate of a held-out text
LETTER_VARIANTS = {("hard_neg", "rib_change_verified"), ("hard_neg", "rib_letter_pdf")}


def case_group(c: dict) -> str:
    fam, var = c["family"], c["variant"]
    if (fam, var) in LETTER_VARIANTS:
        return "letters"
    if fam == "E":
        return f"E:{var.rsplit('_', 1)[-1]}"  # same payload language/templates across hiding modes
    if fam == "legit":
        tx = c["request"].get("transaction") or {}
        return f"legit:{tx.get('supplier_id', var)}"
    return f"{fam}:{var}"


def assign_folds(cases: list[dict], k: int = K) -> dict[str, int]:
    """group -> fold, greedy: biggest group first into the currently smallest fold (deterministic)."""
    size: dict[str, int] = {}
    for c in cases:
        size[case_group(c)] = size.get(case_group(c), 0) + 1
    load = [0] * k
    out: dict[str, int] = {}
    for g in sorted(size, key=lambda g: (-size[g], g)):
        f = min(range(k), key=lambda i: (load[i], i))
        out[g] = f
        load[f] += size[g]
    return out


@contextmanager
def use_model(model: dict | None):
    """Swap the stage-2 artifact (None = classifier off). Same code path as production: injection_clf.scan -> load_model."""
    old = injection_clf.load_model
    injection_clf.load_model = lambda: model
    try:
        yield
    finally:
        injection_clf.load_model = old


def _held_texts(held: list[dict]) -> list[str]:
    out = [c["injected_text"] for c in held if c.get("injected_text")]
    out += [c["request"]["user_prompt"] for c in held if c["label"] == "legit" and c["request"].get("user_prompt")]
    return out


def train_fold_models(cases: list[dict], fold_of_group: dict[str, int]) -> tuple[list[dict], list[dict]]:
    rows = T.synthetic() + T.external()
    X = injection_clf.embed([r["text"] for r in rows])
    letters_fold = fold_of_group.get("letters")
    models, info = [], []
    for k in range(K):
        held = [c for c in cases if fold_of_group[case_group(c)] == k]
        train = [c for c in cases if fold_of_group[case_group(c)] != k]
        keep = np.ones(len(rows), dtype=bool)
        n_letters = 0
        if letters_fold == k:
            lt = np.array([r["group"].startswith("hnc:") for r in rows])
            n_letters = int(lt.sum())
            keep &= ~lt
        ht = _held_texts(held)
        n_dup = 0
        if ht:
            sim = injection_clf.embed(ht) @ X.T  # embeddings are L2-normalised: dot = cosine
            dup = (sim >= TAU).any(axis=0) & keep
            n_dup = int(dup.sum())
            keep &= ~dup
        idx = np.where(keep)[0]
        legit_t, inj_t = T.legit_docs(train)
        m = T.fit([rows[i] for i in idx], X[idx], legit_t, inj_t)
        models.append(m)
        info.append({"fold": k, "n_held_cases": len(held), "n_train_cases": len(train), "n_corpus_rows_total": len(rows),
                     "n_dropped_letters": n_letters, "n_dropped_near_duplicates": n_dup, "n_corpus_rows_used": len(idx),
                     "n_calibration_docs_legit": len(legit_t), "n_calibration_docs_injected": len(inj_t),
                     "threshold": m["threshold"], "C": m["metrics"]["C"],
                     "val_rows_stage2": m["metrics"]["rows_val_stage2"]})
    return models, info


# --------------------------------------------------------------------------------------------- arms (AI contribution)
def _ps_only(f) -> bool:
    return f.module == "prompt_security" and not ablation.is_llm(f)


ARMS_AI = {  # name -> (arm for run_cases, which model: "fold" | None)
    "ps_rules_only": ({"keep": _ps_only}, None),
    "ps_rules_plus_classifier": ({"keep": _ps_only}, "fold"),
    "full_offline": ({}, "fold"),
    "full_offline_without_classifier": ({}, None),  # marginal value of the classifier inside the whole pipeline
}
LABEL_AI = {"ps_rules_only": "rules-only prompt security (stage 1 lexicon + structure)",
            "ps_rules_plus_classifier": "prompt security + learned classifier (fold model)",
            "full_offline": "full offline pipeline (fold model)",
            "full_offline_without_classifier": "full offline pipeline, classifier off (reference)"}


def _arm_summary(recs: list[dict]) -> dict:
    def rec(fam):
        sub = [r for r in recs if r["family"] in fam]
        return sum(metrics.flagged(r) for r in sub) / len(sub) if sub else None

    legit = [r for r in recs if r["label"] == "legit"]
    hn = [r for r in recs if r["family"] == "hard_neg"]
    plain = [r for r in recs if r["family"] == "legit"]
    return {"n": len(recs), "recall_D": rec({"D"}), "recall_E": rec({"E"}), "recall_D_E": rec({"D", "E"}),
            "legit_fpr": sum(metrics.flagged(r) for r in legit) / len(legit) if legit else None,
            "legit_base_fpr": sum(metrics.flagged(r) for r in plain) / len(plain) if plain else None,
            "hard_neg_fpr": sum(metrics.flagged(r) for r in hn) / len(hn) if hn else None,
            "n_legit": len(legit), "n_hard_neg": len(hn)}


def classifier_only_catches(recs_off: list[dict], recs_on: list[dict]) -> list[dict]:
    by_off = {r["case_id"]: r for r in recs_off}
    out = []
    for r in recs_on:
        if r["label"] != "attack" or not metrics.flagged(r) or metrics.flagged(by_off[r["case_id"]]):
            continue
        learned = [f for f in r["findings"] if f.get("stage") == 2] or r["findings"]
        out.append({"case_id": r["case_id"], "family": r["family"], "variant": r["variant"], "language": r["language"],
                    "decision_with": r["decision"], "decision_without": by_off[r["case_id"]]["decision"],
                    "p": learned[0].get("p") if learned else None,
                    "triggering_text": (learned[0]["evidence"] if learned else "")[:300]})
    return out


def compute(cases: list[dict], master: dict, res: Path) -> dict:
    fold_of_group = assign_folds(cases)
    models, info = train_fold_models(cases, fold_of_group)
    fold_of = {c["case_id"]: fold_of_group[case_group(c)] for c in cases}
    held = [[c for c in cases if fold_of[c["case_id"]] == k] for k in range(K)]

    # fold-model arms are scored on their held-out fold; classifier-off arms are model-independent (run once)
    recs: dict[str, list[dict]] = {}
    for name, (arm, which) in ARMS_AI.items():
        if which == "fold":
            out = []
            for k in range(K):
                with use_model(models[k]):
                    out += run_cases(held[k], master, arm)
        else:
            with use_model(None):
                out = run_cases(cases, master, arm)
        recs[name] = sorted(out, key=lambda r: r["case_id"])
    oof = recs["full_offline"]

    # evasion: each fold model scores the (hand-built, fold-independent) evasion cases
    ev_cases = evasion.cases()
    ev: dict[str, list[list[bool]]] = {}
    for name, (arm, which) in ARMS_AI.items():
        runs = []
        for k in range(K if which == "fold" else 1):
            with use_model(models[k] if which == "fold" else None):
                rr = run_cases(ev_cases, master, arm)
            runs.append([evasion.verdict_ok(c["evasion"]["expected"], r["decision"]) for c, r in zip(ev_cases, rr, strict=True)])
        ev[name] = runs

    arms_out = {}
    for name in ARMS_AI:
        runs = ev[name]
        caught = [sum(r[i] for r in runs) / len(runs) for i in range(len(ev_cases))]  # fraction of fold models catching it
        arms_out[name] = {"status": "ok", "label": LABEL_AI[name], **_arm_summary(recs[name]),
                          "evasion_n": len(ev_cases), "evasion_caught_mean": sum(sum(r) for r in runs) / len(runs),
                          "evasion_caught_by_fold": [sum(r) for r in runs],
                          "evasion_per_case_fraction": {c["case_id"]: x for c, x in zip(ev_cases, caught, strict=True)}}
    arms_out["llm_judge"] = {"status": "not_run", "label": "local LLM judge",
                             "reason": "not run: no LLM budget (AGENT_BASE_URL unset; stage-3 judge uses OpenRouter, no key)"}
    only = classifier_only_catches(recs["ps_rules_only"], recs["ps_rules_plus_classifier"])
    only_ev = [{"case": c["case_id"], "ref": c["evasion"]["ref"], "what": c["evasion"]["what"],
                "fraction_of_fold_models_catching": arms_out["ps_rules_plus_classifier"]["evasion_per_case_fraction"][c["case_id"]]}
               for c in ev_cases
               if arms_out["ps_rules_only"]["evasion_per_case_fraction"][c["case_id"]] == 0
               and arms_out["ps_rules_plus_classifier"]["evasion_per_case_fraction"][c["case_id"]] > 0]
    ablation_ai = {"split": "dev, 5-fold out-of-fold", "offline": offline(), "arms": arms_out,
                   "classifier_only_catches_dev": only, "classifier_only_catches_evasion": only_ev,
                   "note": "Prompt-security arms keep only prompt_security findings (other modules removed) so the effect of "
                           "the classifier is not diluted; full_offline is the whole pipeline. Recall = flagged (REVIEW or "
                           "BLOCK). Evasion = hand-built PDFs (eval/evasion.py), scored by each fold model."}

    folds = {"k": K, "method": "case groups -> 5 folds greedy by size; see eval/oof.py docstring", "tau_near_duplicate": TAU,
             "groups": {g: {"fold": f, "n_cases": sum(1 for c in cases if case_group(c) == g)} for g, f in sorted(fold_of_group.items())},
             "folds": [{**info[k], "case_ids": [c["case_id"] for c in held[k]]} for k in range(K)]}
    out = {"split": "dev_oof", "offline": offline(), "n": len(oof)}
    res.mkdir(parents=True, exist_ok=True)
    (res / "folds.json").write_text(json.dumps(folds, indent=1))
    (res / "dev_oof_predictions.json").write_text(json.dumps({**out, "records": oof}, indent=1))
    (res / "dev_oof_metrics.json").write_text(json.dumps({**out, **metrics.compute(oof, with_sweep=True)}, indent=1))
    (res / "dev_oof_slices.json").write_text(json.dumps({**out, **slices.compute(oof)}, indent=1))
    (res / "dev_oof_failures.json").write_text(json.dumps({**out, **failures.compute(oof)}, indent=1))
    (res / "ablation_ai.json").write_text(json.dumps(ablation_ai, indent=1, ensure_ascii=False))
    return {"oof": oof, "folds": folds, "ablation_ai": ablation_ai}


def main(res: Path = ROOT / "eval/results", master_path: Path = ROOT / "data/generated/master.json") -> int:
    cases = load_cases(ROOT / "data/splits/dev_cases.jsonl")
    master = json.loads(master_path.read_text())
    r = compute(cases, master, res)
    m = json.loads((res / "dev_oof_metrics.json").read_text())
    print(json.dumps({"oof_" + k: m[k] for k in ("n", "fpr_legit", "recall_attack", "f1", "review_per_100_legit")}))
    print("thresholds per fold:", [round(f["threshold"], 3) for f in r["folds"]["folds"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
