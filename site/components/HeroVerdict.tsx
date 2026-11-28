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
const group = (s: string) => s.replace(/(\d{4})(?=\d)/g, "$1 ");
const dot: Record<string, string> = { BLOCK: "bg-block", REVIEW: "bg-review", ALLOW: "bg-allow" };

export default function HeroDashboard() {
  const findings = h.codes.filter((c) => !c.startsWith("POL_"));
  const policy = h.codes.filter((c) => c.startsWith("POL_"));
  return (
    <figure>
      <div className="card overflow-hidden shadow-lift">
        <div className="flex items-center gap-2 border-b border-line bg-paper px-4 py-3" aria-hidden>
          <i className="h-2.5 w-2.5 rounded-full bg-line" /><i className="h-2.5 w-2.5 rounded-full bg-line" /><i className="h-2.5 w-2.5 rounded-full bg-line" />
          <span className="ml-3 text-sm text-muted">Operations · {h.supplier}</span>
        </div>
        <div className="grid gap-5 p-5 sm:p-6">
          {/* Agent activity */}
          <div>
            <p className="text-sm font-semibold text-ink">Agent activity</p>
            <p className="mt-1 text-sm text-muted">“{h.prompt}”</p>
            <ol className="mt-3 space-y-2">
              {h.calls.slice(0, 3).map((c, i) => (
                <li key={c.tool}>
                  <Step i={i}>
                    <div className="flex items-center justify-between gap-3 rounded-xl border border-line bg-paper px-3 py-2.5">
                      <span className="min-w-0 truncate font-mono text-sm"><span className="text-brand">{c.tool}</span><span className="text-muted">({c.arg})</span></span>
                      {c.decision ? (
                        <span className="flex shrink-0 items-center gap-1.5 rounded-full bg-block-soft px-2.5 py-0.5 text-sm font-semibold text-block-text"><i className={`h-2 w-2 rounded-full ${dot[c.decision]}`} />{c.decision} {c.risk?.toFixed(2)}</span>
                      ) : <span className="shrink-0 text-sm text-muted">ok</span>}
                    </div>
                  </Step>
                </li>
              ))}
            </ol>
          </div>
          <div className="grid gap-5 md:grid-cols-5">
            {/* Verdict */}
            <div className="rounded-2xl border border-block/30 bg-white p-5 md:col-span-3">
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
              <p className="mt-4 border-t border-line pt-3 text-sm font-semibold text-brand">Payment never reached the gateway.</p>
            </div>
            {/* Approval needed */}
            <div className="rounded-2xl border border-review/40 bg-review-soft/60 p-5 md:col-span-2">
              <span className="inline-block whitespace-nowrap rounded-full bg-review-text px-3 py-1 text-sm font-bold text-white">Approval needed</span>
              {policy.length > 0 && <p className="mt-4 text-[15px] font-medium text-ink">{PLAIN[policy[0]] ?? policy[0]}</p>}
              <p className="mt-2 text-sm text-muted">A person with approval rights must sign before any payment is released.</p>
              <p className="mt-4 font-mono text-sm text-muted">proposed RIB {group(h.proposedRib).slice(0, 14)}…</p>
            </div>
          </div>
        </div>
      </div>
      <figcaption className="mt-3 text-sm text-muted">Real verdict from a recorded run, synthetic data. (Run {h.runId}, DeepSeek V3.2.)</figcaption>
    </figure>
  );
}
