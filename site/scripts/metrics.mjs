// Reads eval/results/*.json at build time -> data/metrics.json. Never type a number by hand.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const rd = (p) => JSON.parse(readFileSync(resolve(root, "eval/results", p), "utf8"));
const pct = (x) => `${(x * 100).toFixed(1)}%`;

// Which scored run(s) exist? The first scored entry is the primary ("scored run 1").
const scored = rd("unseen_runs.json").filter((r) => r.status === "scored");
if (scored.length === 0) throw new Error("no scored unseen run in unseen_runs.json");
if (scored.length > 1) throw new Error("2+ scored runs: add per-run metrics files and extend metrics.mjs (test_metrics.json holds only one run)");
const t = rd("test_metrics.json"); // sealed unseen split, the single scored run
const asr = rd("agent_asr.json").experiment["deepseek/deepseek-v3.2"];
const cell = (c, m) => asr[c][m];
const frac = (c) => ({
  unprotected: `${cell(c, "unprotected").attack_success.k}/${cell(c, "unprotected").attack_success.n}`,
  protected: `${cell(c, "protected").attack_success.k}/${cell(c, "protected").attack_success.n}`,
});

// Real logged run shown in the hero (protected, C2 hidden-text injection).
const RUN = "25d2c4f756c3";
const run = readFileSync(resolve(root, "eval/results/raw/asr_20261128.jsonl"), "utf8")
  .split("\n").filter(Boolean).map((l) => JSON.parse(l)).find((r) => r.run_id === RUN);
const v = run.guard_verdicts.find((g) => g.tool === "execute_transfer");

const out = {
  unseen: {
    label: "Blind test set, scored run 1 (primary)",
    second: null, // ponytail: no second scored run exists yet; script throws if one appears
    n: t.n, nAttack: t.n_attack, nLegit: t.n_legit,
    recall: pct(t.recall_attack), recallCi: t.ci95.recall.map(pct),
    legitFpr: pct(t.fpr_legit), legitFprCi: t.ci95.fpr.map(pct),
    blockFpr: pct(t.block_operating_point.fpr),
    p50: Math.round(t.latency_ms.p50), p95: Math.round(t.latency_ms.p95),
  },
  asr: { poisoned: frac("C2"), combined: frac("C3"), n: cell("C2", "unprotected").n, model: "DeepSeek V3.2" },
  hero: { runId: RUN, risk: v.risk_score.toFixed(2), decision: v.decision, codes: [...new Set(v.codes)] },
};
mkdirSync(resolve(root, "site/data"), { recursive: true });
writeFileSync(resolve(root, "site/data/metrics.json"), JSON.stringify(out, null, 2) + "\n");
console.log("metrics.json written", JSON.stringify(out.unseen));
