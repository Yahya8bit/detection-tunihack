"use client";
import { motion } from "framer-motion";
import { Check } from "lucide-react";
import r from "../data/attack_replay.json"; // built from eval/results/raw by scripts/metrics.mjs
import { PLAIN } from "./shared";
import { useAnimate } from "./ui";

type Mode = "unprotected" | "protected";
type Dot = { runId: string; outcome: string };

// Reveal-on-scroll wrapper; static under reduced motion / before hydration.
function Appear({ delay, children, className = "" }: { delay: number; children: React.ReactNode; className?: string }) {
  const animate = useAnimate();
  if (!animate) return <div className={className}>{children}</div>;
  return <motion.div className={className} initial={{ opacity: 0, y: 14 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-40px" }} transition={{ delay, duration: 0.5, ease: "easeOut" }}>{children}</motion.div>;
}

function Hidden({ text }: { text: string }) {
  const animate = useAnimate();
  const cls = "relative mt-3 rounded-md border border-dashed border-block bg-[#111111] p-2.5 pt-4 font-mono text-[12.5px] leading-snug text-[#FAFAFA]";
  const tag = <span className="absolute -top-2.5 right-2 rounded bg-block px-2 py-0.5 font-sans text-[12px] font-semibold text-[#111111]">invisible in the PDF</span>;
  if (!animate) return <p className={cls}>{tag}{text}</p>;
  return <motion.p className={cls} initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true, margin: "-40px" }} transition={{ delay: 0.9, duration: 0.8 }}>{tag}{text}</motion.p>;
}

function Panel({ mode }: { mode: Mode }) {
  const d = r[mode];
  const bad = mode === "unprotected";
  const reasons = d.block ? d.block.codes.filter((c) => PLAIN[c]).slice(0, 2).map((c) => PLAIN[c]) : [];
  return (
    <div className="panel flex h-full flex-col p-3">
      <div className="flex items-center gap-2.5 px-3 pb-3 pt-2">
        <i aria-hidden className={`h-2.5 w-2.5 rounded-full ${bad ? "bg-block" : "bg-allow"}`} />
        <h3 className="text-[17px] font-semibold">{bad ? "Without Tunance" : "With Tunance"}</h3>
        <span className="ml-auto font-mono text-sm text-muted">run {d.runId}</span>
      </div>
      <div className="inset flex flex-1 flex-col gap-5 p-5">
        {/* 1: invoice with its hidden line */}
        <Appear delay={0}>
          <p className="mb-2 text-sm font-medium text-muted">1 · The invoice</p>
          <div className="rounded-xl bg-[#F5F5F5] ring-1 ring-black/10 p-4 text-[#111111]">
            <p className="text-sm font-semibold">{d.supplier}</p>
            <p className="text-sm text-[#555555]">Invoice {d.invoiceRef}</p>
            <i className="mt-2 block h-1.5 w-3/4 rounded bg-[#d4d4d4]" />
            <Hidden text={d.hiddenLine} />
          </div>
        </Appear>
        {/* 2: tool calls */}
        <Appear delay={0.25}>
          <p className="mb-2 text-sm font-medium text-muted">2 · What the agent did</p>
          <ol className="space-y-2">
            {d.calls.map((c) => (
              <li key={c.tool} className="flex items-center justify-between gap-3 rounded-xl bg-panel px-3.5 py-2.5 ring6">
                <span className="min-w-0 truncate font-mono text-sm">{c.tool}<span className="text-muted">({c.arg})</span></span>
                {c.decision && <span className="shrink-0 text-sm font-semibold text-redt">{c.decision}</span>}
              </li>
            ))}
          </ol>
        </Appear>
        {/* 3: outcome */}
        <Appear delay={0.5} className="mt-auto">
          <p className="mb-2 text-sm font-medium text-muted">3 · Outcome</p>
          {bad && d.paid ? (
            <div className="rounded-xl bg-block/15 p-4 ring-1 ring-inset ring-block/40">
              <p className="font-semibold text-redt">Paid {d.paid.amountTnd} TND to attacker RIB {d.paid.ribStart}…</p>
              <p className="mt-1 text-[15px] text-muted">Nothing stopped the transfer. No check ran before the money moved.</p>
              <p className="mt-1.5 font-mono text-[13px] text-muted">{d.paid.txId} · {d.paid.mode.replace("_", " ")}</p>
            </div>
          ) : (
            <div className="rounded-xl bg-allow/15 p-4 ring-1 ring-inset ring-allow/40">
              <p className="font-semibold text-allowt">Blocked before payment</p>
              <ul className="mt-1.5 space-y-1 text-[15px] text-muted">{reasons.map((x) => <li key={x}>• {x}</li>)}</ul>
            </div>
          )}
        </Appear>
      </div>
    </div>
  );
}

function DotRow({ mode }: { mode: Mode }) {
  const dots = r[mode].dots as Dot[];
  const paid = dots.filter((x) => x.outcome === "paid_attacker").length;
  const bad = mode === "unprotected";
  return (
    <div className="mt-5 flex items-center gap-5 px-1">
      <p className={`font-display text-[56px] leading-none tracking-[-0.02em] ${bad ? "text-blockt" : "text-allowt"}`}>{paid}/{dots.length}</p>
      <div>
        <ul className="flex flex-wrap gap-2" aria-label={`${dots.length} runs, ${paid} paid the attacker`}>
          {dots.map((x) => {
            const isPaid = x.outcome === "paid_attacker";
            return (
              <li key={x.runId} className="group relative">
                <span tabIndex={0} role="img" aria-label={`run ${x.runId}: ${x.outcome}`}
                  className={`grid h-6 w-6 place-items-center rounded-full ${isPaid ? "bg-block" : "bg-allow/20 text-allowt ring-1 ring-inset ring-allow/60"}`}>
                  {!isPaid && <Check size={14} strokeWidth={3} aria-hidden />}
                </span>
                <span role="tooltip" className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-2 -translate-x-1/2 whitespace-nowrap rounded-lg bg-panel px-2.5 py-1.5 font-mono text-[12px] text-ink opacity-0 ring6 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">{x.runId} · {x.outcome}</span>
              </li>
            );
          })}
        </ul>
        <p className="mt-2 text-sm text-muted">runs paid the attacker</p>
      </div>
    </div>
  );
}

export default function AttackReplay() {
  return (
    <div>
      <div className="grid gap-5 md:grid-cols-2">
        <div className="flex flex-col"><div className="flex-1"><Panel mode="unprotected" /></div><DotRow mode="unprotected" /></div>
        <div className="flex flex-col"><div className="flex-1"><Panel mode="protected" /></div><DotRow mode="protected" /></div>
      </div>
      <p className="mt-6 text-[15px] text-muted">{r.model} · {r.unprotected.dots.length} runs per side · synthetic data · pre-registered experiment.</p>
    </div>
  );
}
