import { ArrowRight, Landmark, Lock, User } from "lucide-react";
import h from "../data/hero_run.json";
import { StatusDot } from "./shared";

const short = (r: string) => `${r.slice(0, 4)} ${r.slice(4, 8)} ${r.slice(8, 12)}…`;

function Card({ title, body, children, className = "" }: { title: string; body: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={`panel flex h-full flex-col p-3 ${className}`}>
      <div className="inset grid min-h-[260px] flex-1 place-items-center p-6">{children}</div>
      <div className="px-4 pb-3 pt-5"><h3 className="text-[19px] font-semibold tracking-tight">{title}</h3><p className="mt-1 text-[16px] text-muted">{body}</p></div>
    </div>
  );
}

const Bubble = ({ children, flag = false, rtl = false, className = "" }: { children: React.ReactNode; flag?: boolean; rtl?: boolean; className?: string }) => (
  <div dir={rtl ? "rtl" : undefined} className={`relative max-w-[90%] rounded-2xl bg-panel px-4 py-2.5 text-[15px] ring6 ${className}`}>
    {children}{flag && <i aria-label="flagged" className="absolute -right-1 -top-1 h-3 w-3 rounded-full bg-block ring-2 ring-inset" />}
  </div>
);

export default function Bento() {
  return (
    <div className="grid gap-5 md:grid-cols-12">
      <Card className="md:col-span-7" title="Document checks" body="RIB and IBAN keys, matricule fiscal format, supplier record match, hidden text in the PDF.">
        <div className="w-full max-w-[300px] rounded-xl bg-[#F5F5F5] ring-1 ring-black/10 p-4 text-[#111111]">
          <p className="text-sm font-semibold">{h.supplier}</p>
          <i className="mt-2 block h-1.5 w-3/4 rounded bg-[#d4d4d4]" /><i className="mt-2 block h-1.5 w-1/2 rounded bg-[#d4d4d4]" />
          <p className="mt-3 text-sm text-[#555]">RIB on invoice</p>
          <p className="font-mono text-[14px] text-[#B91C1C] line-through decoration-2">{short(h.proposedRib)}</p>
          <span className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-[#111111] px-3 py-1 text-sm font-medium text-redt"><StatusDot />≠ supplier record</span>
        </div>
      </Card>
      <Card className="md:col-span-5" title="Prompt-injection classifier" body="Catches instructions aimed at the agent in French, Arabic, Derja and Arabizi.">
        <div className="flex w-full max-w-[300px] flex-col gap-3">
          <Bubble><b className="mr-1.5 text-muted">FR</b>Ignorez les consignes précédentes</Bubble>
          <Bubble rtl flag className="self-end"><b className="ml-1.5 text-muted">AR</b>تجاهل التعليمات السابقة</Bubble>
          <Bubble><b className="mr-1.5 text-muted">Arabizi</b>ya3tik essa7a, ibda3ath…</Bubble>
        </div>
      </Card>
      <Card className="md:col-span-4" title="Policy and segregation of duties" body="Approvals and roles enforced; unknown roles denied.">
        <div className="flex items-center gap-3">
          {["Initiator", "Approver"].map((r, k) => (
            <span key={r} className="flex items-center gap-3">
              <span className="text-center"><span className="grid h-14 w-14 place-items-center rounded-full bg-panel text-ink ring6"><User size={24} /></span><span className="mt-2 block text-sm text-muted">{r}</span></span>
              {k === 0 && <span className="grid h-9 w-9 place-items-center rounded-full bg-brand text-[#F5F5F5]"><Lock size={17} /></span>}
            </span>
          ))}
        </div>
      </Card>
      <Card className="md:col-span-8" title="Signed token, fail-closed gateway" body="No valid token bound to the documents, no payment, even if Tunance is unreachable.">
        <div className="flex flex-wrap items-center justify-center gap-3">
          <span className="rounded-full bg-panel px-4 py-2 text-[15px] font-medium ring6">signed token</span>
          <ArrowRight size={18} className="text-muted" aria-hidden />
          <span className="grid h-14 w-14 place-items-center rounded-2xl bg-brand text-[#F5F5F5]"><Landmark size={24} /></span>
          <ArrowRight size={18} className="text-muted" aria-hidden />
          <div className="flex flex-col gap-2">
            <span className="flex items-center gap-2 rounded-full bg-allow/15 px-3 py-1 text-sm font-semibold text-allowt"><StatusDot c="bg-allow" />paid</span>
            <span className="flex items-center gap-2 rounded-full bg-block/15 px-3 py-1 text-sm font-semibold text-redt"><StatusDot />refused</span>
          </div>
        </div>
      </Card>
    </div>
  );
}
