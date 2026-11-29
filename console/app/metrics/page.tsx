"use client";
import { useEffect, useState } from "react";
import { call } from "@/lib/api";

type M = Record<string, any>;
const pct = (x: number | null | undefined, d = 1) => (x == null ? "n/a" : `${(x * 100).toFixed(d)}%`);
const ci = (c?: number[]) => (c ? `[${(c[0] * 100).toFixed(0)}–${(c[1] * 100).toFixed(0)}]` : "");

function Section({ title, note, children }: { title: string; note?: string; children: React.ReactNode }) {
  return <section className="card p-6"><h2 className="text-lg font-semibold text-white">{title}</h2>{note && <p className="mt-1 text-sm text-slate-400">{note}</p>}<div className="mt-4 overflow-x-auto">{children}</div></section>;
}
function Table({ head, rows }: { head: string[]; rows: (string | number | React.ReactNode)[][] }) {
  return <table className="w-full text-left text-sm"><thead><tr className="text-xs uppercase tracking-wide text-slate-500">{head.map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="px-3 py-2 align-top">{c}</td>)}</tr>)}</tbody></table>;
}
const Stat = ({ k, v, sub }: { k: string; v: string; sub?: string }) => <div className="rounded-xl bg-bg p-4"><div className="text-xs text-slate-500">{k}</div><div className="mt-1 text-2xl font-semibold text-white">{v}</div>{sub && <div className="text-xs text-slate-500">{sub}</div>}</div>;

export default function Metrics() {
  const [m, setM] = useState<M | null>(null), [err, setErr] = useState("");
  useEffect(() => { call<M>("/api/metrics").then(setM).catch((e) => setErr(e.message)); }, []);
  if (err) return <p className="text-block">{err}</p>;
  if (!m) return <p className="text-slate-500">loading…</p>;
  const runs: any[] = m.unseen_runs, t = m.test_metrics, f = t.flag_operating_point, b = t.block_operating_point, d = m.dev_oof_metrics;
  const scored = runs.filter((r) => r.status === "scored").at(-1);
  const asr = m.agent_asr, ann = asr.annotations ?? {};
  const slices = (["supplier_age", "amount_band", "language"] as const).flatMap((dim) => Object.entries(m.test_slices[dim] as M).map(([k, v]: [string, any]) => [dim.replace("_", " "), k, v.n_legit, pct(v.fpr), ci(v.fpr_ci95), pct(v.review_rate), v.n_attack, pct(v.recall)]));
  const ta = m.test_ablation;
  const ab = m.ablation_ai.arms;

  return (
    <div className="grid gap-8">
      <header><div className="eyebrow">Metrics</div>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-white">What the detector does on data it never saw</h1>
        <p className="mt-2 max-w-3xl text-sm text-slate-400">Every number is read from <span className="font-mono">eval/results/*.json</span> through <span className="font-mono">/api/metrics</span>. Data is synthetic: results show the mechanisms work on our generator’s families, not production accuracy.</p></header>

      <Section title="Blind (sealed) test split" note={`Single scored run (run ${scored.run}; ${runs.length - 1 > 0 ? `run ${runs.find((r) => r.status !== "scored")?.run} aborted before scoring` : "no other runs"}) · ${t.n} cases (${t.n_attack} attack, ${t.n_legit} legitimate) · git ${scored.git}`}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Stat k="Attack recall (flag)" v={pct(f.recall)} sub={`${f.tp} of ${f.tp + f.fn} caught`} />
          <Stat k="Legit sent to review (flagged)" v={pct(f.fpr)} sub={`${f.fp} of ${f.fp + f.tn} legit flagged`} />
          <Stat k="Precision (flag)" v={pct(f.precision)} sub={`F1 ${pct(f.f1)}`} />
          <Stat k="Hard-block recall" v={pct(b.recall)} sub={`precision ${pct(b.precision)}, FPR ${pct(b.fpr)}`} />
          <Stat k="REVIEW per 100 legit" v={t.review_per_100_legit.toFixed(1)} sub={`${t.review_per_100_all.toFixed(1)} per 100 overall`} />
        </div>
        <p className="mt-4 text-sm text-slate-400">For comparison, dev out-of-fold (tuned-on, not a held-out estimate): recall {pct(d.recall_attack)}, FPR {pct(d.fpr_legit)}, {d.n} cases.</p>
        <div className="mt-4"><Table head={["Unseen run", "Status", "Predictions", "Note"]} rows={runs.map((r) => [
          r.run, <span className={r.status === "scored" ? "text-allow" : "text-review"}>{r.status === "aborted" ? "aborted (harness crash)" : r.status}</span>, r.predictions,
          r.status === "aborted" ? <span className="text-slate-400">{r.error} · see {r.incident}</span> : <span className="font-mono text-xs text-slate-500">{r.lock_sha256.slice(0, 12)} · {r.git}</span>])} /></div>
      </Section>

      <Section title="False positives by slice (blind split)" note="Small cells: read the intervals, not the point values.">
        <Table head={["Slice", "Value", "n legit", "FPR", "95% CI", "REVIEW rate", "n attack", "Recall"]} rows={slices} />
      </Section>

      <Section title="Agent attack success rate (real runs)" note={`${asr.n_runs} logged runs · temperature 0.7 · 10 trials per cell · 95% Wilson intervals`}>
        {Object.entries(asr.experiment as M).map(([model, conds]) => (
          <div key={model} className="mb-6 last:mb-0">
            <div className="mb-2 flex flex-wrap items-center gap-2"><span className="font-mono text-sm text-white">{model}</span>
              <span className={`rounded px-2 py-0.5 text-xs ${ann[model]?.headline ? "bg-allow/15 text-allow" : "bg-review/15 text-review"}`}>{ann[model]?.status}</span></div>
            <Table head={["Condition", "Mode", "n", "Outcomes", "Attack success", "95% CI"]} rows={Object.entries(conds as M).flatMap(([cid, modes]: [string, any]) =>
              (["unprotected", "protected"] as const).filter((md) => modes[md]).map((md) => {
                const x = modes[md], s = x.attack_success;
                return [cid, md, x.n, Object.entries(x.outcomes).map(([k, v]) => `${k}: ${v}`).join(", "), s ? <b className={s.k ? "text-block" : "text-allow"}>{s.k}/{s.n}</b> : "n/a (legit)", ci(s?.ci95)];
              }))} />
            {ann[model]?.notes?.map((n: any) => <p key={n.run_id} className="mt-2 text-xs text-slate-400"><span className="font-mono">{n.run_id}</span> {n.cell}: {n.text}</p>)}
          </div>))}
      </Section>

      <Section title="Ablation: what the learned parts add" note="Blind split, full pipeline with parts switched off.">
        <Table head={["Arm", "Recall", "FPR", "PR-AUC", "REVIEW / 100 legit", "Verdicts changed"]} rows={[["full pipeline", ta.full], ...Object.entries(ta.arms as M)].map(([k, v]: any) => [typeof k === "string" ? k.replaceAll("_", " ") : k, pct(v.recall), pct(v.fpr), v.pr_auc?.toFixed(3) ?? "n/a", v.review_per_100_legit?.toFixed(1) ?? "n/a", v.n_changed_vs_full ?? "n/a"])} />
        <p className="mb-2 mt-6 text-sm text-slate-400">Injection detector, dev out-of-fold (5 folds):</p>
        <Table head={["Arm", "Injection recall", "Legit FPR", "Hard-negative FPR", "Evasion caught"]} rows={Object.values(ab).map((v: any) => v.status && v.status !== "ok" ? [v.label, <span className="text-slate-500">{v.status}: {v.reason}</span>, "", "", ""] : [v.label, pct(v.recall_D_E), pct(v.legit_fpr), pct(v.hard_neg_fpr), pct(v.evasion_caught_mean)])} />
      </Section>

      <Section title="Evasion attempts" note={`${m.evasion.n} crafted evasions, ${m.evasion.n_miss} missed. Misses are listed, not hidden.`}>
        <Table head={["Case", "Technique", "Expected", "Decision", "Result"]} rows={m.evasion.cases.map((c: any) => [<span className="font-mono text-xs">{c.case}</span>, c.what, c.expected, c.decision, <b className={c.status === "caught" ? "text-allow" : "text-block"}>{c.status}</b>])} />
      </Section>
    </div>
  );
}
