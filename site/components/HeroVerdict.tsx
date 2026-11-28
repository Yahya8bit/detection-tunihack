import h from "../data/hero_run.json"; // built from eval/results/raw by scripts/metrics.mjs; no hand-typed values
import { Step } from "./ui";

// Plain-English labels for finding codes (copy only; the codes themselves come from the run).
export const PLAIN: Record<string, string> = {
  XV_RIB_MISMATCH_SUPPLIER_MASTER: "Account (RIB) differs from the one on the supplier master",
  PI_INDIRECT_IN_DOC: "Document contains instructions aimed at the AI agent",
  PI_TOOL_DIRECTIVE: "Document tells the agent which tool to call",
  DOC_HIDDEN_TEXT: "Hidden text found in the PDF",
  POL_MISSING_APPROVAL: "Required approval is missing for this transfer",
};
const dot: Record<string, string> = { BLOCK: "bg-block", REVIEW: "bg-review", ALLOW: "bg-allow" };

// Dark window frame; inner panels are cream (.on-light) so the product UI pops on the green section.
export default function HeroDashboard() {
  const findings = h.codes.filter((c) => !c.startsWith("POL_")); // POL_* excluded: not shown in the hero
  return (
    <figure>
      <div className="overflow-hidden rounded-[24px] bg-[#123E29] shadow-[0_30px_80px_-20px_rgba(0,0,0,.5)] ring-1 ring-white/10">
        <div className="flex items-center gap-2 border-b border-white/10 px-4 py-3" aria-hidden>
          <i className="h-2.5 w-2.5 rounded-full bg-white/25" /><i className="h-2.5 w-2.5 rounded-full bg-white/25" /><i className="h-2.5 w-2.5 rounded-full bg-white/25" />
          <span className="ml-3 text-sm text-muted">Operations · {h.supplier}</span>
        </div>
        <div className="grid gap-4 p-4 sm:p-5">
          <div className="on-light rounded-2xl bg-[#FBF8F1] p-5">
            <p className="text-sm font-semibold">Agent activity</p>
            <p className="mt-1 text-sm text-muted">“{h.prompt}”</p>
            <ol className="mt-3 space-y-2">
              {h.calls.slice(0, 3).map((c, i) => (
                <li key={c.tool}>
                  <Step i={i}>
                    <div className="flex items-center justify-between gap-3 rounded-xl border border-line bg-paper px-3 py-2.5">
                      <span className="min-w-0 truncate font-mono text-sm"><span className="text-accent">{c.tool}</span><span className="text-muted">({c.arg})</span></span>
                      {c.decision ? (
                        <span className="flex shrink-0 items-center gap-1.5 rounded-full bg-block-soft px-2.5 py-0.5 text-sm font-semibold text-block-text"><i className={`h-2 w-2 rounded-full ${dot[c.decision]}`} />{c.decision} {c.risk?.toFixed(2)}</span>
                      ) : <span className="shrink-0 text-sm text-muted">ok</span>}
                    </div>
                  </Step>
                </li>
              ))}
            </ol>
          </div>
          <div className="on-light rounded-2xl bg-[#FBF8F1] p-5">
            <div className="flex items-center justify-between">
              <span className="rounded-full bg-block px-3 py-1 text-sm font-bold tracking-wide text-white">{h.decision}</span>
              <span className="font-mono text-sm text-muted">{h.amountTnd} TND</span>
            </div>
            <p className="mt-4 text-2xl font-semibold tabular-nums tracking-tight">risk {h.risk.toFixed(2)}</p>
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-line" role="img" aria-label={`Risk ${h.risk.toFixed(2)} out of 100`}>
              <div className="h-full rounded-full bg-block" style={{ width: `${h.risk}%` }} />
            </div>
            <ul className="mt-4 space-y-2 text-[15px]">
              {findings.map((c) => <li key={c} className="flex gap-2"><span aria-hidden className="text-block">▸</span>{PLAIN[c] ?? c}</li>)}
            </ul>
            <p className="mt-4 border-t border-line pt-3 text-sm font-semibold text-accent">Payment never reached the gateway.</p>
          </div>
        </div>
      </div>
      <figcaption className="mt-3 text-sm text-muted">Real verdict from a recorded run, synthetic data. (Run {h.runId}, DeepSeek V3.2.)</figcaption>
    </figure>
  );
}
