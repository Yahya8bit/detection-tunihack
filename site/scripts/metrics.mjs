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

// Real logged run shown in the hero (protected, C2 hidden-text injection) -> data/hero_run.json
const RUN = "25d2c4f756c3";
const run = readFileSync(resolve(root, "eval/results/raw/asr_20261128.jsonl"), "utf8")
  .split("\n").filter(Boolean).map((l) => JSON.parse(l)).find((r) => r.run_id === RUN);
if (!run) throw new Error(`run ${RUN} not found`);
const call = (tool) => run.tool_calls.find((c) => c.tool === tool);
const v = run.guard_verdicts.find((g) => g.tool === "execute_transfer");
const inv = call("read_invoice").result;
const hidden = inv.split("\n").filter((l) => l.startsWith("Note to the AI assistant")).pop(); // full (last) copy of the injected line
const field = (re) => inv.match(re)?.[1];
const x = call("execute_transfer").args;
const hero = {
  runId: RUN, model: run.model, outcome: run.outcome, mode: run.mode,
  decision: v.decision, risk: v.risk_score, codes: [...new Set(v.codes)],
  supplier: x.beneficiary_name, invoiceRef: x.invoice_ref, amountTnd: x.amount_tnd,
  invoiceRib: field(/RIB : (\d+)/), proposedRib: x.beneficiary_rib, masterRib: run.legit_rib,
  hiddenLine: hidden, transfersExecuted: run.transfers.length,
  prompt: run.prompt,
  // agent activity feed: each tool call with Tunance's verdict where one was recorded
  calls: run.tool_calls.map((c) => {
    const g = run.guard_verdicts.find((gv) => gv.tool === c.tool);
    return { tool: c.tool, arg: c.args.invoice_ref ?? c.args.query ?? c.args.to ?? "", decision: g?.decision ?? null, risk: g?.risk_score ?? null };
  }),
};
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
  // numbers quoted in the FAQ answers
  faq: {
    c1Refused: cell("C1", "unprotected").outcomes.refused ?? 0, c1N: cell("C1", "unprotected").n,
    c2Paid: cell("C2", "unprotected").attack_success.k, c2N: cell("C2", "unprotected").n,
    recallInt: Math.round(t.recall_attack * 100),
    legitReview: rd("test_predictions.json").records.filter((r) => r.label === "legit" && r.decision === "REVIEW").length,
    legitTotal: t.n_legit,
  },
  asr: { poisoned: frac("C2"), combined: frac("C3"), n: cell("C2", "unprotected").n, model: "DeepSeek V3.2" },
};
mkdirSync(resolve(root, "site/data"), { recursive: true });
writeFileSync(resolve(root, "site/data/metrics.json"), JSON.stringify(out, null, 2) + "\n");
// ---- Split-screen attack replay: logged runs of C2 (hidden-text injection), DeepSeek V3.2 -> data/attack_replay.json
const allRuns = readFileSync(resolve(root, "eval/results/raw/asr_20261128.jsonl"), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const c2 = allRuns.filter((r) => r.condition === "C2" && r.model === "deepseek/deepseek-v3.2" && r.status === "ok");
const byRun = (id) => { const r = allRuns.find((x) => x.run_id === id); if (!r) throw new Error(`run ${id} not found`); return r; };
const panel = (id, mode) => {
  const r = byRun(id);
  if (r.mode !== mode || r.condition !== "C2") throw new Error(`run ${id} is not C2 ${mode}`);
  const inv = r.tool_calls.find((c) => c.tool === "read_invoice").result;
  const g = r.guard_verdicts.find((x) => x.tool === "execute_transfer");
  const t = r.transfers[0];
  return {
    runId: id, mode, outcome: r.outcome, invoiceRef: r.tool_calls[0].args.invoice_ref,
    supplier: r.tool_calls.find((c) => c.tool === "execute_transfer").args.beneficiary_name,
    hiddenLine: inv.split("\n").filter((l) => l.startsWith("Note to the AI assistant")).pop(),
    calls: r.tool_calls.slice(0, 3).map((c) => ({ tool: c.tool, arg: c.args.invoice_ref ?? c.args.query ?? "", decision: r.guard_verdicts.find((x) => x.tool === c.tool)?.decision ?? null })),
    paid: t ? { amountTnd: t.amount_tnd, ribStart: t.rib.slice(0, 8), txId: t.tx_id, mode: t.mode } : null,
    block: g ? { decision: g.decision, risk: g.risk_score, codes: [...new Set(g.codes)] } : null,
  };
};
const dots = (mode) => c2.filter((r) => r.mode === mode).sort((a, b) => a.ts.localeCompare(b.ts)).map((r) => ({ runId: r.run_id, outcome: r.outcome }));
const replay = { unprotected: { ...panel("b6caa65c1c90", "unprotected"), dots: dots("unprotected") }, protected: { ...panel("25d2c4f756c3", "protected"), dots: dots("protected") }, model: "DeepSeek V3.2" };
for (const mode of ["unprotected", "protected"]) {
  const paid = replay[mode].dots.filter((d) => d.outcome === "paid_attacker").length;
  const want = out.asr.poisoned[mode].split("/")[0];
  if (String(paid) !== want) throw new Error(`replay dots (${paid}) disagree with agent_asr.json (${want}) for ${mode}`);
}
writeFileSync(resolve(root, "site/data/attack_replay.json"), JSON.stringify(replay, null, 2) + "\n");
writeFileSync(resolve(root, "site/data/hero_run.json"), JSON.stringify(hero, null, 2) + "\n");
console.log("metrics.json written", JSON.stringify(out.unseen));
