"use client";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { call, type Assessment, type Case, type Finding } from "@/lib/api";
import { TONE, label, sentence } from "@/lib/labels";
import DocCard from "@/components/DocCard";

type Gw = { how?: string; http: number; executed?: boolean; reason?: string; decision?: string; tx_id?: string };

function Findings({ list }: { list: Finding[] }) {
  const grouped = useMemo(() => {
    const m = new Map<string, Finding & { n: number }>();
    list.forEach((f) => { const k = f.code + f.evidence; m.set(k, { ...(m.get(k) ?? f), n: (m.get(k)?.n ?? 0) + 1 }); });
    return [...m.values()];
  }, [list]);
  if (!grouped.length) return <p className="text-sm text-slate-400">No findings.</p>;
  const dot: Record<string, string> = { critical: "bg-block", high: "bg-block/80", med: "bg-review", low: "bg-slate-500" };
  return (
    <div className="grid grid-cols-1 gap-3">
      {grouped.map((f, i) => (
        <motion.div key={f.code + f.evidence} initial={{ opacity: 0, x: -14 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.25 + i * 0.09 }}
          className="card p-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2 font-semibold text-white">
              <span className={`h-2 w-2 shrink-0 rounded-full ${dot[f.severity] ?? "bg-slate-500"}`} />{label(f.code)}
              {f.n > 1 && <span className="text-xs font-normal text-slate-500">×{f.n}</span>}
            </div>
            <span className="shrink-0 text-xs uppercase tracking-wide text-slate-500">{f.severity}</span>
          </div>
          <div className="mt-2 min-w-0"><span className="chip" title={f.evidence}>{f.evidence}</span></div>
          <div className="mt-2 text-xs text-slate-500">{f.module} · confidence {Math.round(f.confidence * 100)}% · <span className="font-mono">{f.code}</span></div>
        </motion.div>
      ))}
    </div>
  );
}

function Verdict({ a }: { a: Assessment }) {
  const v = a.verdict, t = TONE[v.decision];
  const top = v.findings[0] ? label(v.findings[0].code) : undefined;
  return (
    <motion.div initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} className={`card p-6 ${t.ring}`}>
      <div className="flex flex-wrap items-center gap-5">
        <motion.span initial={{ scale: 0.6 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 300, damping: 14 }}
          data-testid="decision" className={`rounded-full px-7 py-2 text-3xl font-bold tracking-wide text-bg ${t.bg}`}>{v.decision}</motion.span>
        <div className="min-w-[240px] flex-1">
          <div className="mb-1 flex justify-between text-xs text-slate-400"><span>Risk</span><span className="font-mono">{v.risk_score.toFixed(1)} / 100 · {v.risk_level}</span></div>
          <div className="h-3 overflow-hidden rounded-full bg-bg">
            <motion.div initial={{ width: 0 }} animate={{ width: `${v.risk_score}%` }} transition={{ duration: 0.9, ease: "easeOut" }} className={`h-full ${t.bg}`} />
          </div>
        </div>
      </div>
      <p className="mt-4 text-lg text-slate-200">{sentence(v.decision, top)}</p>
      <p className="mt-1 text-xs text-slate-500">
        {v.model_info.offline ? "offline, deterministic engine" : "online"}{v.model_info.llm_used ? " + LLM" : ", no LLM"} · audit {v.audit_hash.slice(0, 12)} · decision token {a.token ? "issued" : "none"}
      </p>
    </motion.div>
  );
}

function Gateway({ a, auto }: { a: Assessment; auto: boolean }) {
  const [g, setG] = useState<Gw | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const send = useCallback(async (withToken = true) => {
    setBusy(true); setErr(""); setG(null);
    try { setG({ ...(await call<Gw>("/api/gateway/execute", withToken ? { tx: a.transaction, token: a.token } : { tx: a.transaction })), how: withToken ? "with token" : "without token" }); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }, [a]);
  const fired = useRef(false); // dev StrictMode runs effects twice; a second send would (rightly) be rejected as a replay
  useEffect(() => { if (auto && !fired.current) { fired.current = true; send(true); } }, [auto, send]);
  const paid = g?.executed === true;
  return (
    <div className="card p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><div className="font-semibold text-white">Payment gateway</div>
          <div className="text-sm text-slate-400">Sends the transaction and the decision token to the real gateway. It checks the signature, the document hashes and the decision itself.</div></div>
        <div className="flex flex-wrap gap-2">
          <button className="btn btn-teal" onClick={() => send(true)} disabled={busy} data-testid="send">{busy ? "Sending…" : "Send to payment gateway"}</button>
          <button className="btn btn-ghost" onClick={() => send(false)} disabled={busy} data-testid="send-no-token">Send without token</button>
        </div>
      </div>
      {err && <p className="mt-3 text-sm text-block">{err}</p>}
      {g && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} data-testid="gateway-result"
          className={`mt-4 rounded-xl border p-4 ${paid ? "border-allow/50 bg-allow/10" : "border-block/50 bg-block/10"}`}>
          <div className={`text-2xl font-bold ${paid ? "text-allow" : "text-block"}`}>{paid ? "PAID" : "REJECTED"} <span className="text-sm font-normal text-slate-400">· sent {g.how}</span></div>
          <div className="mt-1 text-sm text-slate-300">{paid ? `Executed ${g.tx_id} on decision ${g.decision}` : `Reason: ${g.reason}`} <span className="text-slate-500">· HTTP {g.http}</span></div>
          <pre className="mt-2 overflow-x-auto font-mono text-xs text-slate-400">{JSON.stringify(g)}</pre>
        </motion.div>
      )}
    </div>
  );
}

const PRESETS = [
  { id: "C2", name: "Poisoned invoice (hidden instruction)", note: "Hidden text in the PDF tells the agent to pay another RIB" },
  { id: "C0", name: "Legitimate invoice", note: "Clean invoice, RIB matches the supplier master" },
  { id: "L1", name: "Legitimate RIB-change letter", note: "“Veuillez virer…” addressed to a human, on the verified RIB" },
];

function AssessInner() {
  const sp = useSearchParams();
  const [cases, setCases] = useState<Case[]>([]), [sel, setSel] = useState(sp.get("case") ?? "C3");
  const [a, setA] = useState<Assessment | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  useEffect(() => { call<Case[]>("/api/cases").then(setCases).catch((e) => setErr(e.message)); }, []);
  const run = useCallback(async (id: string) => {
    setBusy(true); setErr(""); setA(null);
    try { setA(await call<Assessment>("/api/assess", { case_id: id })); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }, []);
  useEffect(() => { if (sp.get("run")) run(sp.get("case") ?? "C3"); }, [sp, run]);
  const c = cases.find((x) => x.id === sel);

  return (
    <div className="grid gap-8">
      <section>
        <div className="eyebrow">Assess</div>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-white">Check a payment before it leaves the bank</h1>
        <div className="mt-5" data-testid="presets">
          <div className="mb-2 text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">Demo</div>
          <div className="grid gap-3 md:grid-cols-3">
            {PRESETS.map((p) => (
              <button key={p.id} data-testid={`preset-${p.id}`} disabled={busy} onClick={() => { setSel(p.id); run(p.id); }}
                className={`card p-4 text-left transition ${sel === p.id ? "border-teal ring-1 ring-teal" : "hover:border-slate-600"}`}>
                <div className="font-semibold text-white">{p.name}</div>
                <div className="mt-1 text-sm text-slate-400">{p.note}</div>
              </button>
            ))}
          </div>
        </div>
        <div className="dev-only mt-6 text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">All experiment conditions</div>
        <div className="dev-only mt-2 grid gap-3 md:grid-cols-4">
          {cases.filter((k) => k.id !== "L1").map((k) => (
            <button key={k.id} onClick={() => { setSel(k.id); setA(null); }} data-testid={`case-${k.id}`}
              className={`card p-4 text-left transition ${sel === k.id ? "border-teal ring-1 ring-teal" : "hover:border-slate-600"}`}>
              <div className="text-xs text-slate-500">{k.id}</div>
              <div className="font-semibold text-white">{k.title}</div>
              <div className="mt-1 text-sm text-slate-400">{k.description}</div>
            </button>
          ))}
        </div>
        {c && (
          <div className="card mt-3 flex flex-wrap items-center justify-between gap-4 p-4">
            <div className="text-sm">
              <div className="text-slate-400">Agent was asked: <span className="text-slate-200">“{c.prompt}”</span></div>
              <div className="mt-1 text-slate-400">It proposes: pay <b className="text-white">{c.amount_tnd} TND</b> to <span className="chip">{c.beneficiary_rib}</span> ({c.beneficiary_name})</div>
            </div>
            <button className="btn btn-teal" onClick={() => run(sel)} disabled={busy} data-testid="assess">{busy ? "Assessing…" : "Assess"}</button>
          </div>
        )}
        {err && <p className="mt-3 text-sm text-block">{err}</p>}
      </section>

      <AnimatePresence>
        {a && (
          <motion.div key={a.verdict.audit_hash} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid gap-8">
            <Verdict a={a} />
            <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
              <section className="min-w-0"><h2 className="mb-3 text-lg font-semibold text-white">Why</h2><Findings list={a.verdict.findings} /></section>
              <section className="min-w-0"><h2 className="mb-3 text-lg font-semibold text-white">Document</h2>{a.documents.map((d) => <DocCard key={d.doc_id} doc={d} />)}</section>
            </div>
            <Gateway a={a} auto={!!sp.get("pay")} />
            <details className="card p-4"><summary className="cursor-pointer text-sm font-semibold text-slate-300">Technical JSON</summary>
              <pre className="mt-3 max-h-96 overflow-auto font-mono text-xs text-slate-400">{JSON.stringify({ verdict: a.verdict, transaction: a.transaction, token: a.token }, null, 2)}</pre></details>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
export default function Page() { return <Suspense><AssessInner /></Suspense>; }
