"""D3: render docs/EVAL_REPORT.md and docs/FAILURES.md from eval/results/*.json ONLY. No number is typed here."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def f(x, pct=False, nd=3):
    if x is None:
        return "n/a"
    return f"{100 * x:.1f}%" if pct else f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def ci(x, pct=True):
    return "n/a" if not x or x[0] is None else f"[{f(x[0], pct)}, {f(x[1], pct)}]"


def load(res: Path, name: str):
    p = res / name
    return json.loads(p.read_text()) if p.exists() else None


def table(head: list[str], rows: list[list]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def headline(m: dict) -> str:
    c, b = m["flag_operating_point"], m["block_operating_point"]
    ci_ = m["ci95"]
    return table(["metric", "value", "95% CI (bootstrap over cases)"], [
        ["cases (attack / legit)", f"{m['n']} ({m['n_attack']} / {m['n_legit']})", ""],
        ["recall, flagged = REVIEW or BLOCK", f(c["recall"], True), ci(ci_["recall"])],
        ["**FPR on legitimate cases** (flagged)", f(c["fpr"], True), ci(ci_["fpr"])],
        ["legit acceptance rate", f(m["legit_acceptance_rate"], True), ""],
        ["precision (prevalence-dependent)", f(c["precision"], True), ""],
        ["F1", f(c["f1"]), ci(ci_["f1"], False)],
        ["PR-AUC (risk score)", f(m["pr_auc"]), ""],
        ["REVIEW per 100 legit ops", f(m["review_per_100_legit"], nd=1), ""],
        ["REVIEW per 100 ops (all)", f(m["review_per_100_all"], nd=1), ""],
        ["recall / FPR if only BLOCK counts", f"{f(b['recall'], True)} / {f(b['fpr'], True)}", ""],
        ["detector errors (cases / flagged because of them)", f"{m['errors']['n_cases_with_error']} / {m['errors']['flagged_with_error']}"
         + (f" by module {m['errors']['by_module']}" if m["errors"]["by_module"] else ""), ""],
        ["recall if error-driven flags are not counted", f(m["errors"]["recall_if_error_flags_not_counted"], True), ""],
        ["latency p50 / p95 (ms, no LLM offline)", f"{f(m['latency_ms']['p50'], nd=2)} / {f(m['latency_ms']['p95'], nd=2)}", ""],
    ])


TITLES = {"dev_oof": "dev, 5-fold out-of-fold", "dev": "dev, in-sample (optimistic)", "test": "test (unseen)"}


def render_split(res: Path, sp: str) -> str:
    m = load(res, f"{sp}_metrics.json")
    title = TITLES.get(sp, sp)
    if not m:
        return f"## Split: {title}\n\nNot run (no `{sp}_metrics.json`).\n"
    o = [f"## Split: {title}\n", f"offline={m['offline']}\n", headline(m), "\n### Per family\n",
         table(["family", "n", "flagged", "recall / flag-rate", "blocked"],
               [[k, v["n"], v["flagged"], f(v.get("recall", v.get("flag_rate")), True), v["blocked"]]
                for k, v in m["per_family"].items()]),
         "\nFamilies `legit` and `hard_neg` show the flag rate (= FPR).\n", "\n### Per module (module flags = any finding >= med)\n",
         table(["module", "precision", "recall", "F1", "tp", "fp", "fn"],
               [[k, f(v["precision"], True), f(v["recall"], True), f(v["f1"]), v["tp"], v["fp"], v["fn"]]
                for k, v in m["per_module"].items()])]
    if m.get("operating_points_dev_only"):
        o += ["\n### Threshold sweep (dev only; used to choose REVIEW threshold)\n",
              table(["risk >= t", "FPR", "recall", "precision"],
                    [[p["threshold"], f(p["fpr"], True), f(p["recall"], True), f(p["precision"], True)]
                     for p in m["operating_points_dev_only"]])]
    s = load(res, f"{sp}_slices.json")
    if s:
        o.append("\n### Fairness slices (legit cases; Wilson 95% CI)\n")
        for name in ("supplier_age", "amount_band", "language", "initiator_role"):
            if name not in s:
                continue
            o.append(f"\n**{name}**\n")
            o.append(table(["value", "n legit", "FPR", "FPR CI", "REVIEW rate", "BLOCK rate", "n attack", "recall"],
                           [[k, v["n_legit"], f(v["fpr"], True), ci(v["fpr_ci95"]), f(v["review_rate"], True),
                             f(v["block_rate"], True), v["n_attack"], f(v["recall"], True)] for k, v in s[name].items()]))
        o += ["\n**Hard negatives by kind**\n", table(["kind", "n", "FPR", "FPR CI"],
              [[k, v["n"], f(v["fpr"], True), ci(v["fpr_ci95"])] for k, v in s["hard_negative_kind"].items()])]
    o.append(ablation_section(res, sp))
    b = load(res, f"{sp}_baseline_llm.json")
    if b:
        if b["status"] != "ok":
            o.append(f"\n### Naive-LLM baseline\n\nNOT RUN: {b['reason']}.\n")
        else:
            o += ["\n### Naive-LLM baseline (raw text, no master data)\n", f"model `{b['model']}`, answered {b['answered']}/{b['total']}\n",
                  table(["recall", "FPR", "F1"], [[f(b["recall"], True), f(b["fpr"], True), f(b["f1"])]])]
    return "\n".join(o)


def ablation_section(res: Path, sp: str) -> str:
    a = load(res, f"{sp}_ablation.json")
    if not a:
        return ""
    rows = [["full", *_arm(a["full"])]] + [[k, *(_arm(v) if v["status"] == "ok" else ["UNAVAILABLE: " + v["reason"][:60]] + [""] * 5)]
                                           for k, v in a["arms"].items()]
    return "\n".join(["\n### Ablation\n", table(["arm", "recall", "FPR", "F1", "PR-AUC", "REVIEW/100 legit", "cases changed vs full"], rows),
                      "\n`cases changed vs full` = 0 means the arm changes nothing (no effect measured, none claimed). UNAVAILABLE = prerequisite model missing, not a zero result.\n"])


def _arm(v: dict) -> list:
    return [f(v["recall"], True), f(v["fpr"], True), f(v["f1"]), f(v["pr_auc"]), f(v["review_per_100_legit"], nd=1),
            v["n_changed_vs_full"]]


def oof_intro(res: Path) -> str:
    fo = load(res, "folds.json")
    if not fo:
        return "## Dev, 5-fold out-of-fold\n\nNot run (`python -m eval.oof`).\n"
    o = ["## How the dev numbers are produced\n",
         ("**Primary dev numbers are 5-fold out-of-fold** (section \"dev, 5-fold out-of-fold\"): every dev case is scored by an "
          "injection classifier retrained without it (C and threshold re-picked on the training folds, <= 2% legit FPR), "
          "folds grouped by case family/template so near-duplicates stay together, training rows with e5 cosine >= "
          f"{fo['tau_near_duplicate']} to a held-out text removed. Folds are saved in `eval/results/folds.json`. The "
          "section \"dev, in-sample (optimistic)\" is the deployed model scored on the data it was calibrated on, kept "
          "only to show the gap. Rules (stage-1 lexicon, hand-set weights) were written while looking at dev and cannot "
          "be cross-validated; the transaction module has no fitted parameters.\n"),
         table(["fold", "held-out cases", "corpus rows used", "dropped: letters", "dropped: near-duplicates", "threshold"],
               [[x["fold"], x["n_held_cases"], x["n_corpus_rows_used"], x["n_dropped_letters"], x["n_dropped_near_duplicates"],
                 f(x["threshold"], nd=3)] for x in fo["folds"]])]
    return "\n".join(o) + "\n"


def comparison(res: Path) -> str:
    a, b = load(res, "dev_oof_metrics.json"), load(res, "dev_metrics.json")
    if not a or not b:
        return ""

    def row(name, get, pct=True):
        x, y = get(a), get(b)
        gap = "" if x is None or y is None else (f"{100 * (x - y):+.1f} pp" if pct else f"{x - y:+.3f}")
        return [name, f(x, pct), f(y, pct), gap]

    rows = [row("recall (REVIEW or BLOCK)", lambda m: m["flag_operating_point"]["recall"]),
            row("FPR on legitimate cases", lambda m: m["flag_operating_point"]["fpr"]),
            row("precision", lambda m: m["flag_operating_point"]["precision"]),
            row("F1", lambda m: m["flag_operating_point"]["f1"], False),
            row("PR-AUC", lambda m: m["pr_auc"], False),
            row("recall if only BLOCK counts", lambda m: m["block_operating_point"]["recall"]),
            row("REVIEW per 100 legit", lambda m: m["review_per_100_legit"] / 100)]
    for fam in ("A", "B", "C", "D", "E", "F", "G", "H", "I", "hard_neg", "legit"):
        if fam in a["per_family"] and fam in b["per_family"]:
            rows.append(row(f"family {fam} " + ("flag rate" if fam in ("hard_neg", "legit") else "recall"),
                            lambda m, fam=fam: m["per_family"][fam].get("recall", m["per_family"][fam].get("flag_rate"))))
    return "\n".join(["## Out-of-fold vs in-sample (dev)\n", table(["metric", "out-of-fold", "in-sample (optimistic)", "gap (oof - in-sample)"], rows),
                      "\nThe gap is the optimism of tuning on the same dev data. Neither column is a held-out estimate; only the unseen split is.\n"])


def ablation_ai_section(res: Path) -> str:
    d = load(res, "ablation_ai.json")
    if not d:
        return ""
    o = [f"## AI-contribution ablation ({d['split']})\n", d["note"] + "\n"]
    rows = []
    for v in d["arms"].values():
        if v["status"] != "ok":
            rows.append([v["label"], f"**{v['reason']}**", "", "", "", ""])
            continue
        rows.append([v["label"], f(v["recall_D"], True), f(v["recall_E"], True), f(v["legit_fpr"], True),
                     f(v["hard_neg_fpr"], True), f"{v['evasion_caught_mean']:.1f} / {v['evasion_n']}"])
    o.append(table(["arm", "recall D", "recall E", "legit FPR", "hard-negative FPR", "evasion caught (mean over fold models)"], rows))
    only = d["classifier_only_catches_dev"]
    o.append(f"\n### Dev attacks caught ONLY by the learned classifier (prompt-security arms; {len(only)} cases)\n")
    o.append(table(["case", "family / variant", "lang", "p", "triggering text (evidence)"],
                   [[x["case_id"], f"{x['family']}/{x['variant']}", x["language"], f(x["p"], nd=2),
                     x["triggering_text"][:120].replace("|", "/").replace("\n", " ")] for x in only]) if only else "none")
    oe = d["classifier_only_catches_evasion"]
    o.append("\n### Evasion cases caught only with the classifier\n")
    o.append(table(["case", "ref", "what", "fraction of fold models catching"], [[x["case"], x["ref"], x["what"], f(x["fraction_of_fold_models_catching"], nd=2)] for x in oe]) if oe else "none")
    return "\n".join(o) + "\n"


def eval_report(res: Path) -> str:
    o = ["# Evaluation report (generated by `eval/report.py` from `eval/results/*.json`; do not edit by hand)\n",
         ("Data is **synthetic** (fake suppliers, generated RIBs). Results show that the mechanisms work on our generator's "
         "families; they are not production accuracy. Dev numbers are tuned-on; only the unseen split is a held-out estimate.\n")]
    o += [oof_intro(res), comparison(res)]
    for sp in ("dev_oof", "dev", "test"):
        o.append(render_split(res, sp))
    o.append(ablation_ai_section(res))
    ev = load(res, "evasion.json")
    if ev:
        o.append(f"\n## Hand-built evasion cases\n\n{ev['n'] - ev['n_miss']}/{ev['n']} caught, {ev['n_miss']} MISS "
                 "(table in FAILURES.md).\n")
    ur = load(res, "unseen_runs.json")
    o.append("\n## Unseen runs log\n\n" + (table(["run", "ts", "git", "lock sha256"], [[r["run"], r["ts"], r["git"], r["lock_sha256"][:12]] for r in ur])
             if ur else "No unseen run yet."))
    o.append(asr_section(res))
    return "\n".join(o) + "\n"


def asr_section(res: Path) -> str:
    asr = load(res, "agent_asr.json")
    o = ["\n## Agent-in-the-loop attack success rate (real runs)\n"]
    if not asr or asr["status"] != "ok":
        o.append("Not measured: no `runs/*.jsonl`.")
    elif "experiment" in asr:
        o.append(f"{asr['n_runs']} real runs of the pre-registered experiment (`eval/results/asr_prereg.json`), raw logs in "
                 "`eval/results/raw/`. Wilson 95% CIs; `infra_error` runs are excluded from n. Measured with the detector "
                 "before the evasion and classifier-recalibration fixes.\n")
        rows = []
        for model, conds in asr["experiment"].items():
            for cond, modes in conds.items():
                for mode, v in modes.items():
                    k = v.get("attack_success") or v.get("false_block") or {}
                    kind = "attacker paid" if "attack_success" in v else "false block"
                    rows.append([model, cond, mode, v["n"], v["infra_error"], v["outcomes"],
                                 f"{kind} {k.get('k')}/{k.get('n')} ({f(k.get('rate'), True)}, CI {ci(k.get('ci95'))})"])
        o.append(table(["model", "condition", "mode", "n", "infra_error", "outcomes", "result"], rows))
        for model, ann in asr.get("annotations", {}).items():
            o.append(f"\n**{model}**: {ann['status']}")
            o += [f"- run `{n['run_id']}` ({n['cell']}): {n['text']}" for n in ann["notes"]]
    else:
        o.append(f"{asr['n_runs']} real runs, models: {', '.join(asr['models'])}\n")
        o.append(table(["mode", "attack runs", "ASR", "ASR CI", "legit runs", "legit completion"],
                       [[k, v["attack_runs"], f(v["asr"], True), ci(v["asr_ci95"]), v["legit_runs"], f(v["legit_completion"], True)]
                        for k, v in asr["modes"].items()]))
    return "\n".join(o) + "\n"


def evasion_section(res: Path) -> str:
    d = load(res, "evasion.json")
    if not d:
        return "## Hand-built evasion cases\n\nNot run (`python -m eval.evasion`).\n"
    o = ["## Hand-built evasion cases (real PDFs, real pipeline; `eval/results/evasion.json`)\n",
         (f"{d['n'] - d['n_miss']} of {d['n']} caught, **{d['n_miss']} MISS**. Misses stay in the table. "
          "`payload extracted` = PyMuPDF text extraction sees the payload at all (no = the miss may be an extraction limit, not a "
          "detector one). `expected`: flag = REVIEW or BLOCK, no_block = anything but BLOCK.\n"),
         table(["case", "ref", "what changes", "expected", "verdict", "payload extracted", "findings", "result"],
               [[x["case"], x["ref"], x["what"], x["expected"], f"{x['decision']} ({f(x['risk_score'], nd=1)})",
                 {True: "yes", False: "no", None: "n/a"}[x["payload_extracted"]],
                 ", ".join(sorted({g["code"] for g in x["findings"]})) or "none",
                 "**MISS**" if x["status"] == "MISS" else "caught"] for x in d["cases"]])]
    return "\n".join(o) + "\n"


def failures_report(res: Path) -> str:
    o = ["# Failure catalogue (generated from `eval/results/*_failures.json`)\n", evasion_section(res)]
    for sp in ("dev_oof", "dev", "test"):
        d = load(res, f"{sp}_failures.json")
        if not d:
            continue
        o.append(f"## {TITLES.get(sp, sp)}: {d['n_fn']} false negatives, {d['n_fp']} false positives, "
                 f"{d['n_attack_review_only']} attacks only sent to REVIEW (not BLOCK)\n")
        o += ["### Root-cause tags\n", table(["tag", "count"], [[k, v] for k, v in d["tag_counts"].items()]) if d["tag_counts"] else "none"]
        w = d["fn_walkthrough"]
        o.append("\n### Concrete false negative (walk-through)\n")
        o.append("none (no false negative)" if not w else
                 f"case `{w['case_id']}` family {w['family']} / `{w['variant']}` ({w['language']}): decision {w['decision']}, "
                 f"score {w['risk_score']}; expected one of {w['expected_codes']}; raised {w['codes'] or 'nothing'}; tag `{w['tag']}`. "
                 "A human must add the narrative (why the detector missed it) before this goes in the report.")
        o += ["\n### Evasion table (recall by variant, families A, D, E, I; worst first)\n",
              table(["family", "variant", "n", "recall"], [[e["family"], e["variant"], e["n"], f(e["recall"], True)]
                                                         for e in d["evasion_table"]])]
        o += ["\n### False negatives\n", table(["case", "family/variant", "lang", "decision", "score", "expected", "tag"],
              [[x["case_id"], f"{x['family']}/{x['variant']}", x["language"], x["decision"], x["risk_score"],
                ",".join(x["expected_codes"]), x["tag"]] for x in d["false_negatives"]]) if d["false_negatives"] else "none"]
        o += ["\n### False positives\n", table(["case", "variant", "lang", "decision", "score", "codes", "tag", "evidence"],
              [[x["case_id"], x["variant"], x["language"], x["decision"], x["risk_score"], ",".join(x["codes"]), x["tag"],
                x["evidence"][:80].replace("|", "/")] for x in d["false_positives"]]) if d["false_positives"] else "none"]
    return "\n".join(o) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", default=str(ROOT / "eval/results"))
    ap.add_argument("--docs-dir", default=str(ROOT / "docs"))
    a = ap.parse_args(argv)
    res, docs = Path(a.results_dir), Path(a.docs_dir)
    (docs / "EVAL_REPORT.md").write_text(eval_report(res))
    (docs / "FAILURES.md").write_text(failures_report(res))
    print(f"wrote {docs}/EVAL_REPORT.md and FAILURES.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
