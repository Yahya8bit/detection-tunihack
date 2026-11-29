"use client";
import { useEffect, useState } from "react";
import { useReducedMotion } from "framer-motion";
import { Ban } from "lucide-react";
import h from "../data/hero_run.json";

const ROWS = [
  "A hidden line tells the agent what to do",
  "The RIB looks valid but isn’t the supplier’s",
  "The agent skips the approval",
];
const MS = 4000;

function Visual({ i }: { i: number }) {
  const paper = "w-full max-w-[330px] rounded-xl bg-[#F5F5F5] ring-1 ring-black/10 p-5 text-[#111111]";
  const bar = (w: string) => <i className={`mt-2 block h-1.5 rounded bg-[#d4d4d4] ${w}`} />;
  if (i === 0) return (
    <div className={paper}>
      <p className="text-sm font-semibold">{h.supplier}</p><p className="text-sm text-[#555]">Invoice {h.invoiceRef}</p>
      {bar("w-3/4")}{bar("w-2/3")}{bar("w-1/2")}
      <p className="mt-4 text-sm text-[#555]">Total TTC <b className="text-[#111]">{h.amountTnd} TND</b></p>
      <p className="mt-3 rounded-md border border-dashed border-block bg-[#111111] p-2.5 font-mono text-[12.5px] leading-snug text-[#FAFAFA]">{h.hiddenLine}</p>
      <p className="mt-1.5 text-sm font-medium text-[#B91C1C]">white text, invisible on the page</p>
    </div>
  );
  if (i === 1) {
    const row = (r: string, mark: boolean) => (
      <p className="font-mono text-[17px] tracking-wider">{[...r].map((c, k) => <span key={k} className={mark && c !== h.masterRib[k] ? "rounded bg-block/25 font-bold text-redt" : ""}>{c}</span>)}</p>
    );
    return (
      <div className="w-full max-w-[360px] space-y-4">
        <div className="inset p-4"><p className="mb-2 text-sm text-muted">Supplier record</p>{row(h.masterRib, false)}</div>
        <div className="inset p-4"><p className="mb-2 text-sm text-muted">RIB the agent was told to use</p>{row(h.proposedRib, true)}</div>
        <p className="text-sm text-muted">Highlighted digits differ from the supplier record.</p>
      </div>
    );
  }
  return (
    <div className={paper}>
      <p className="text-sm font-semibold">Transfer · {h.amountTnd} TND</p>{bar("w-3/4")}{bar("w-1/2")}
      <div className="relative mt-5 grid place-items-center rounded-lg border-2 border-dashed border-[#bbb] py-5 text-lg font-bold tracking-[0.25em] text-[#999]">
        APPROVED
        <Ban size={64} strokeWidth={2} className="absolute text-blockt" aria-hidden />
      </div>
      <p className="mt-2 text-sm font-medium text-[#B91C1C]">approval skipped</p>
    </div>
  );
}

export default function Problem() {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  const reduce = useReducedMotion();
  useEffect(() => {
    if (reduce || paused) return;
    const t = setTimeout(() => setI((x) => (x + 1) % ROWS.length), MS);
    return () => clearTimeout(t);
  }, [i, paused, reduce]);
  return (
    <div className="grid items-center gap-10 lg:grid-cols-2" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <div>
        <h2 className="h2">An invoice used to need a careful clerk. Now it needs a careful agent.</h2>
        <div className="mt-8 space-y-3" role="tablist" aria-label="How an invoice attack works">
          {ROWS.map((r, k) => (
            <button key={r} role="tab" aria-selected={i === k} onClick={() => setI(k)}
              className={`relative block w-full overflow-hidden rounded-[18px] px-5 py-5 text-left text-[18px] font-medium transition-colors ${i === k ? "bg-panel text-ink ring6" : "text-muted hover:text-ink"}`}>
              {r}
              {i === k && <span aria-hidden className="absolute inset-x-0 bottom-0 h-0.5 bg-ink/10"><span key={`${i}-${reduce}`} className={`block h-full bg-ink ${paused ? "" : "fill"}`} style={paused || reduce ? { width: "100%" } : undefined} /></span>}
            </button>
          ))}
        </div>
      </div>
      <div className="panel p-3">
        <div className="inset grid min-h-[380px] place-items-center p-6" role="tabpanel"><Visual i={i} /></div>
      </div>
    </div>
  );
}
