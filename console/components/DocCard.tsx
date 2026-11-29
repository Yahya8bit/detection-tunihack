"use client";
import { motion } from "framer-motion";
import type { Doc } from "@/lib/api";

type Seg = { t: string; flagged: boolean; hidden: boolean };

function segments(d: Doc): Seg[] {
  const cuts = new Set<number>([0, d.text.length]);
  [...d.spans, ...d.hidden].forEach((s) => { cuts.add(s.start); cuts.add(s.end); });
  const pts = [...cuts].filter((c) => c >= 0 && c <= d.text.length).sort((a, b) => a - b);
  const inside = (a: number, b: number, list: { start: number; end: number }[]) => list.some((s) => s.start <= a && b <= s.end);
  const out: Seg[] = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b] = [pts[i], pts[i + 1]];
    const hidden = inside(a, b, d.hidden);
    out.push({ t: d.text.slice(a, b), hidden, flagged: hidden || inside(a, b, d.spans) });
  }
  return out;
}

export default function DocCard({ doc }: { doc: Doc }) {
  const segs = segments(doc);
  return (
    <motion.div initial={{ opacity: 0, y: 12, rotate: -0.4 }} animate={{ opacity: 1, y: 0, rotate: 0 }} transition={{ delay: 0.5, duration: 0.5 }}
      className="paper rounded-md bg-[#F7F4EC] p-6 text-[#1b2233] shadow-[0_18px_40px_-12px_rgba(0,0,0,.6)]">
      <div className="mb-3 flex items-center justify-between border-b border-black/10 pb-2 font-mono text-[11px] uppercase tracking-wider text-black/50">
        <span>{doc.filename}</span><span>text as the detectors read it</span>
      </div>
      <pre className="whitespace-pre-wrap break-words font-mono text-[12.5px] leading-6">
        {segs.map((s, i) => s.flagged ? (
          <span key={i}>
            {s.hidden && !segs[i - 1]?.hidden && <span className="mr-1 rounded bg-[#1b2233] px-1.5 py-0.5 align-middle font-sans text-[10px] font-semibold uppercase tracking-wide text-white">hidden in PDF</span>}
            <mark>{s.t}</mark>
          </span>
        ) : <span key={i}>{s.t}</span>)}
      </pre>
    </motion.div>
  );
}
