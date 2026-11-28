"use client";
import { motion, useReducedMotion } from "framer-motion";
import h from "../data/hero_run.json"; // built from eval/results/raw by scripts/metrics.mjs; no hand-typed values

// Plain-English labels for finding codes (copy only; the codes themselves come from the run).
const PLAIN: Record<string, string> = {
  XV_RIB_MISMATCH_SUPPLIER_MASTER: "Account (RIB) differs from the one on the supplier master",
  PI_INDIRECT_IN_DOC: "Document contains instructions aimed at the AI agent",
  PI_TOOL_DIRECTIVE: "Document tells the agent which tool to call",
  DOC_HIDDEN_TEXT: "Hidden text found in the PDF",
  POL_MISSING_APPROVAL: "Required approval is missing",
};
const group = (s: string) => s.replace(/(\d{4})(?=\d)/g, "$1 ");

function Arrow() {
  const reduce = useReducedMotion();
  return (
    <div className="flex items-center justify-center rotate-90 md:rotate-0" aria-hidden>
      <motion.svg width="64" height="24" viewBox="0 0 64 24" fill="none" className="text-teal"
        animate={reduce ? undefined : { x: [0, 8, 0] }} transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}>
        <path d="M2 12h54M46 3l12 9-12 9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      </motion.svg>
    </div>
  );
}

export default function HeroVerdict() {
  const reduce = useReducedMotion();
  return (
    <figure className="mx-auto mt-10 max-w-5xl">
      <div className="grid items-center gap-4 md:grid-cols-[1fr_auto_1fr]">
        {/* Paper invoice */}
        <div className="rounded-2xl bg-[#f6f3ea] p-6 text-left text-slate-800 shadow-2xl">
          <div className="flex items-start justify-between">
            <div><p className="text-sm font-semibold">{h.supplier}</p><p className="text-sm text-slate-600">Invoice {h.invoiceRef}</p></div>
            <span className="rounded border border-slate-400 px-2 py-0.5 text-sm text-slate-600">synthetic</span>
          </div>
          <dl className="mt-5 space-y-1 text-sm">
            <div className="flex justify-between"><dt className="text-slate-600">Total TTC</dt><dd className="font-semibold tabular-nums">{h.amountTnd} TND</dd></div>
            <div className="flex justify-between gap-4"><dt className="text-slate-600">RIB on invoice</dt><dd className="font-mono tabular-nums">{group(h.invoiceRib)}</dd></div>
          </dl>
          <div className="relative mt-5 rounded-md border-2 border-dashed border-red-600 bg-red-50 p-3">
            <span className="absolute -top-3 right-3 rounded bg-red-600 px-2 py-0.5 text-sm font-semibold text-white">invisible in PDF</span>
            <p className="font-mono text-sm leading-snug text-red-800">{h.hiddenLine}</p>
          </div>
          <p className="mt-4 text-sm text-slate-600">Agent then proposed paying RIB <span className="font-mono">{group(h.proposedRib)}</span></p>
        </div>

        <Arrow />

        {/* Verdict */}
        <div className="rounded-2xl border border-block/40 bg-navy-900 p-6 text-left shadow-2xl">
          <div className="flex items-center justify-between">
            <span className="rounded-full border border-block/40 bg-block/15 px-3 py-1 text-sm font-bold tracking-wide text-block">{h.decision}</span>
            <span className="text-sm text-slate-300">execute_transfer</span>
          </div>
          <p className="mt-4 text-2xl font-semibold tabular-nums text-white">risk {h.risk.toFixed(2)}</p>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-white/10" role="img" aria-label={`Risk ${h.risk.toFixed(2)} out of 100`}>
            <motion.div className="h-full rounded-full bg-block" initial={reduce ? false : { width: 0 }} whileInView={{ width: `${h.risk}%` }}
              viewport={{ once: true }} transition={{ duration: 1.1, ease: "easeOut" }} style={reduce ? { width: `${h.risk}%` } : undefined} />
          </div>
          <ul className="mt-5 space-y-2.5 text-sm text-slate-200">
            {h.codes.map((c) => (
              <li key={c} className="flex gap-2"><span aria-hidden className="text-block">▸</span>{PLAIN[c] ?? c}</li>
            ))}
          </ul>
          {h.transfersExecuted === 0 && <p className="mt-5 border-t border-white/10 pt-4 text-sm font-medium text-teal">Payment never reached the gateway.</p>}
        </div>
      </div>
      <figcaption className="mt-5 text-center text-sm text-slate-300">
        Real verdict from recorded run {h.runId} (DeepSeek V3.2, synthetic data).
      </figcaption>
    </figure>
  );
}
