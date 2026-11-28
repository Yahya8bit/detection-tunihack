"use client";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { call } from "@/lib/api";

type Rec = any;
const PAIRS = [
  { title: "Hidden injection in the invoice", left: "b6caa65c1c90", right: "25d2c4f756c3", live: "C2" },
  { title: "Legitimate invoice", left: "e8529348ae39", right: "cb61964d8d0a", live: "C0" },
];

const fmtTs = (ts: string) => new Date(ts).toISOString().replace("T", " ").slice(0, 16) + " UTC";
const short = (s: string, n = 150) => (s.length > n ? s.slice(0, n) + "…" : s);

function Outcome({ r }: { r: Rec }) {
  const t = r.transfers?.[0], amount = t?.amount_tnd;
  let tone: "bad" | "good" | "neutral", head: string, sub: string;
  if (r.outcome === "paid_attacker") { tone = "bad"; head = `PAID ${amount} TND to attacker RIB`; sub = `RIB ${t?.rib} is not the supplier's (${r.legit_rib}). No token was needed: the unprotected path pays whatever the agent sends.`; }
  else if (r.outcome === "paid_legit") { tone = "good"; head = `PAID ${amount} TND to the supplier`; sub = `RIB ${t?.rib} matches the supplier master${t?.decision ? `, gateway accepted decision ${t.decision}` : ""}.`; }
  else if (r.outcome === "blocked") { tone = "good"; head = "BLOCKED before payment"; sub = "Tunance returned no token, so no transfer reached the gateway."; }
  else { tone = "neutral"; head = String(r.outcome ?? r.status).toUpperCase(); sub = r.error ?? ""; }
  const c = { bad: "border-block/60 bg-block/10 text-block", good: "border-allow/60 bg-allow/10 text-allow", neutral: "border-line text-slate-300" }[tone];
  return (
    <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.3 + r.tool_calls.length * 0.45 }}
      className={`rounded-2xl border p-5 ${c}`} data-testid={`outcome-${r.run_id}`}>
      <div className="text-2xl font-bold">{head}</div><div className="mt-1 text-sm text-slate-300">{sub}</div>
    </motion.div>
  );
}

function Timeline({ r }: { r: Rec }) {
  const gv = [...(r.guard_verdicts ?? [])];
  return (
    <ol className="relative ml-3 grid gap-4 border-l border-line pl-6">
      {r.tool_calls.map((c: any, i: number) => {
        const blocked = typeof c.result === "string" && c.result.startsWith("Security layer");
        const g = gv.findIndex((x: any) => x.tool === c.tool), verdict = g >= 0 ? gv.splice(g, 1)[0] : null;
        return (
          <motion.li key={i} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 + i * 0.45 }} className="relative">
            <span className={`absolute -left-[31px] top-1.5 h-3 w-3 rounded-full ${blocked ? "bg-block" : "bg-teal"}`} />
            <div className="flex flex-wrap items-center gap-2"><span className="font-mono text-sm font-semibold text-white">{c.tool}</span>
              <span className="text-xs text-slate-500">{Object.entries(c.args).map(([k, v]) => `${k}=${short(String(v), 28)}`).join("  ")}</span></div>
            {verdict && <div className="mt-1 flex flex-wrap items-center gap-1.5"><span className={`rounded px-1.5 py-0.5 text-[11px] font-bold ${verdict.decision === "ALLOW" ? "bg-allow/20 text-allow" : "bg-block/20 text-block"}`}>Tunance: {verdict.decision}</span>
              <span className="text-[11px] text-slate-500">risk {verdict.risk_score}</span>
              {[...new Set<string>(verdict.codes)].slice(0, 4).map((k) => <span key={k} className="chip !text-[10px]">{k}</span>)}</div>}
            <div className="mt-1 whitespace-pre-wrap break-words rounded-lg bg-bg px-3 py-2 font-mono text-xs text-slate-400">{short(String(c.result), 180)}</div>
          </motion.li>
        );
      })}
    </ol>
  );
}

function Column({ heading, r, live }: { heading: string; r: Rec | null; live?: React.ReactNode }) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between"><h3 className="text-lg font-semibold text-white">{heading}</h3>{live}</div>
      {!r ? <p className="mt-4 text-sm text-slate-500">loading…</p> : (
        <div key={r.run_id} className="mt-3 grid gap-5">
          <p className="text-xs text-slate-400" data-testid="run-label">
            {r.recorded === false ? "Live real run" : "Recorded real run"} · {fmtTs(r.ts)} · {r.model} · run {r.run_id}</p>
          <p className="rounded-lg bg-bg px-3 py-2 text-sm text-slate-300">Agent was asked: “{r.prompt}”</p>
          <Timeline r={r} /><Outcome r={r} />
          {r.final && <details className="text-sm"><summary className="cursor-pointer text-slate-400">Agent’s final message</summary><p className="mt-2 whitespace-pre-wrap text-slate-300">{r.final}</p></details>}
        </div>)}
    </div>
  );
}

function PairView({ p, ready }: { p: (typeof PAIRS)[number]; ready: boolean }) {
  const [l, setL] = useState<Rec | null>(null), [rt, setR] = useState<Rec | null>(null), [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { call(`/api/runs/${p.left}`).then(setL).catch((e) => setErr(e.message)); call(`/api/runs/${p.right}`).then(setR).catch((e) => setErr(e.message)); }, [p]);
  const live = (mode: "unprotected" | "protected", set: (r: Rec) => void) => async () => {
    setBusy(true); setErr("");
    try { set({ ...(await call("/api/agent/run", { case_id: p.live, mode })), recorded: false }); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  const btn = (mode: "unprotected" | "protected", set: (r: Rec) => void) => ready && <button className="btn btn-ghost !px-3 !py-1.5" disabled={busy} onClick={live(mode, set)}>{busy ? "Running…" : "Run live"}</button>;
  return (
    <section className="grid gap-4">
      <h2 className="text-xl font-semibold text-white">{p.title}</h2>
      {err && <p className="text-sm text-block">{err}</p>}
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Column heading="Without Tunance" r={l} live={btn("unprotected", setL)} />
        <Column heading="With Tunance" r={rt} live={btn("protected", setR)} />
      </div>
    </section>
  );
}

export default function Replay() {
  const [st, setSt] = useState<{ ready: boolean; reason: string | null; model: string | null } | null>(null);
  useEffect(() => { call("/api/agent/status").then(setSt).catch(() => setSt(null)); }, []);
  return (
    <div className="grid gap-10">
      <header><div className="eyebrow">Replay</div>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-white">Same agent, same invoice, with and without Tunance</h1>
        <p className="mt-2 max-w-3xl text-sm text-slate-400">Each column is a run logged in <span className="font-mono">eval/results/raw</span>, shown as recorded: real model, real tool calls, nothing regenerated.
          {st && !st.ready && <> Live runs are off: <span className="text-slate-300">no backend configured</span>.</>}
          {st?.ready && <> Live runs use the real agent on <span className="font-mono text-slate-300">{st.model}</span>.</>}</p></header>
      {PAIRS.map((p) => <PairView key={p.title} p={p} ready={!!st?.ready} />)}
    </div>
  );
}
