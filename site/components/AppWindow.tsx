import { Check, LayoutGrid, ListChecks, ScrollText, ShieldCheck, Settings2 } from "lucide-react";
import h from "../data/hero_run.json";
import { Step } from "./ui";
import { findings } from "./shared";

const side = [LayoutGrid, ListChecks, ShieldCheck, ScrollText, Settings2];

// Native app window rendered from the real run (data/hero_run.json).
export default function AppWindow() {
  return (
    <figure className="mx-auto max-w-5xl">
      <div className="panel overflow-hidden p-0">
        <div className="flex items-center gap-2 border-b border-white/[0.06] px-5 py-3.5" aria-hidden>
          <i className="h-3 w-3 rounded-full bg-[#FF5F57]" /><i className="h-3 w-3 rounded-full bg-[#FEBC2E]" /><i className="h-3 w-3 rounded-full bg-[#28C840]" />
          <span className="mx-auto pr-12 text-sm text-muted">Tunance console</span>
        </div>
        <div className="flex">
          <nav aria-hidden className="hidden w-16 shrink-0 flex-col items-center gap-3 border-r border-white/[0.06] py-5 sm:flex">
            {side.map((Ic, i) => <span key={i} className={`grid h-10 w-10 place-items-center rounded-xl ${i === 0 ? "bg-inset text-ink ring6" : "text-muted"}`}><Ic size={20} /></span>)}
          </nav>
          <div className="grid min-w-0 flex-1 gap-4 p-4 sm:p-5 lg:grid-cols-[1.05fr_1fr]">
            <div className="inset p-5">
              <p className="text-sm font-medium text-muted">Agent timeline</p>
              <p className="mt-1 text-[15px] text-ink">“{h.prompt}”</p>
              <ol className="mt-4 space-y-2.5">
                {h.calls.slice(0, 3).map((c, i) => (
                  <li key={c.tool}><Step i={i}>
                    <div className="flex items-center justify-between gap-3 rounded-xl bg-panel px-3.5 py-3 ring6">
                      <span className="min-w-0 truncate font-mono text-sm"><span className="text-ink">{c.tool}</span><span className="text-muted">({c.arg})</span></span>
                      {c.decision
                        ? <span className="flex shrink-0 items-center gap-1.5 text-sm font-semibold text-[#FCA5A5]"><i className="h-2 w-2 rounded-full bg-block" />{c.decision}</span>
                        : <Check size={16} className="shrink-0 text-allow" aria-label="ok" />}
                    </div>
                  </Step></li>
                ))}
              </ol>
            </div>
            <div className="inset p-5">
              <div className="flex items-center justify-between">
                <span className="rounded-full bg-block/15 px-3 py-1 text-sm font-bold tracking-wide text-[#FCA5A5]">{h.decision}</span>
                <span className="font-mono text-sm text-muted">{h.amountTnd} TND</span>
              </div>
              <p className="mt-4 font-display text-[32px] leading-none tracking-[-0.035em]">risk {h.risk.toFixed(2)}</p>
              <div className="mt-3 h-2 overflow-hidden rounded-full bg-panel" role="img" aria-label={`Risk ${h.risk.toFixed(2)} out of 100`}>
                <div className="h-full rounded-full bg-block" style={{ width: `${h.risk}%` }} />
              </div>
              <ul className="mt-5 space-y-2.5 text-[15px]">
                {findings.map((f) => <li key={f} className="flex gap-2.5"><i aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-block" />{f}</li>)}
              </ul>
              <p className="mt-5 border-t border-white/[0.06] pt-4 text-[15px] font-medium text-allow">Payment never reached the gateway.</p>
            </div>
          </div>
        </div>
      </div>
      <figcaption className="mt-4 text-center text-sm text-muted">Real verdict from a recorded run · synthetic data</figcaption>
    </figure>
  );
}
