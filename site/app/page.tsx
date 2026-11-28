import m from "../data/metrics.json";
import HeroDashboard from "../components/HeroVerdict";
import { Connector, Faq, Lift, Marquee, Reveal } from "../components/ui";

const GH = "https://github.com/Yahya8bit/detection-tunihack";
const DOCS = `${GH}/blob/integration-r4/docs`;
const base = process.env.NEXT_PUBLIC_BASE ?? "";
const DEMO = "#demo"; // placeholder: replace with the demo video URL

const pill = {
  BLOCK: "bg-block-soft text-block-text border-block/30",
  REVIEW: "bg-review-soft text-review-text border-review/30",
  ALLOW: "bg-allow-soft text-allow-text border-allow/30",
};
const Pill = ({ v }: { v: keyof typeof pill }) => <span className={`inline-block rounded-full border px-3 py-1 text-sm font-bold tracking-wide ${pill[v]}`}>{v}</span>;

// Minimal inline icons (24x24 stroke paths).
const ICONS: Record<string, string> = {
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zm10 3a3 3 0 100-6 3 3 0 000 6z",
  swap: "M7 7h13l-4-4M17 17H4l4 4",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z",
  doc: "M7 3h8l4 4v14H7zM15 3v4h4M10 12h6M10 16h6",
  brain: "M9 4a3 3 0 00-3 3v1a3 3 0 00-2 3 3 3 0 002 3v1a3 3 0 003 3h1V4H9zm6 0a3 3 0 013 3v1a3 3 0 012 3 3 3 0 01-2 3v1a3 3 0 01-3 3h-1V4h1z",
  users: "M16 11a3 3 0 100-6 3 3 0 000 6zM8 12a3 3 0 100-6 3 3 0 000 6zM2 20c0-3 3-5 6-5s6 2 6 5M14 15c3 0 8 1 8 5",
  key: "M15 8a4 4 0 11-3 6.7L4 21v-3H1v-3h3l5.3-5.3A4 4 0 0115 8z",
  list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  link: "M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1",
  chat: "M4 5h16v11H9l-5 4z",
  split: "M4 6h6l4 6h6M4 18h6l4-6",
  out: "M5 12h12M13 6l6 6-6 6",
};
const Icon = ({ n, className = "h-5 w-5" }: { n: string; className?: string }) => (
  <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={ICONS[n]} /></svg>
);
const IconTile = ({ n }: { n: string }) => <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-brand-soft text-brand"><Icon n={n} /></span>;

function Nav() {
  const link = "text-[15px] text-muted hover:text-ink";
  return (
    <header className="sticky top-0 z-50 border-b border-line/70 bg-paper/75 backdrop-blur-xl">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3" aria-label="Main">
        <a href="#top" className="flex items-center gap-2.5 text-lg font-semibold tracking-tight">
          <img src={`${base}/logo.png`} alt="" width={32} height={32} className="h-8 w-8" />Tunance
        </a>
        <div className="hidden items-center gap-7 md:flex">
          {[["Product", "#product"], ["How it works", "#how"], ["Evidence", "#evidence"], ["Pricing", "#pricing"], ["FAQ", "#faq"]].map(([t, h]) => <a key={t} className={link} href={h}>{t}</a>)}
        </div>
        <a href={DEMO} className="btn btn-primary !px-5 !py-2">Watch the demo</a>
      </nav>
    </header>
  );
}

function Hero() {
  return (
    <section id="top" className="relative overflow-hidden px-5 pb-16 pt-12 sm:pt-20">
      <div aria-hidden className="pointer-events-none absolute -right-40 -top-40 h-[560px] w-[760px] rounded-full bg-[radial-gradient(closest-side,rgba(31,107,69,0.16),rgba(227,178,74,0.08)_60%,transparent)]" />
      <div className="relative mx-auto grid max-w-6xl items-center gap-12 lg:grid-cols-[1fr_1.05fr]">
        <Reveal>
          <p className="eyebrow">Security layer for financial AI agents</p>
          <h1 className="mt-4 text-[2.6rem] font-semibold leading-[1.04] tracking-[-0.035em] text-balance sm:text-6xl">Let your AI agents pay invoices. <span className="text-brand">Safely.</span></h1>
          <p className="mt-5 max-w-xl text-lg text-muted">Tunance verifies every payment an AI agent proposes before money moves. Built for Tunisian banks and finance teams, with an explainable verdict on every operation.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <a href={DEMO} className="btn btn-primary">Watch the demo</a>
            <a href={GH} className="btn btn-ghost">View on GitHub</a>
          </div>
        </Reveal>
        <Reveal delay={0.12}><HeroDashboard /></Reveal>
      </div>
    </section>
  );
}

function Threats() {
  return (
    <section aria-label="Threats Tunance catches" className="border-y border-line bg-white py-5">
      <p className="mb-3 text-center text-sm font-semibold uppercase tracking-[0.14em] text-muted">Threats it catches</p>
      <Marquee items={["Hidden instructions in PDFs", "Swapped RIBs", "Split payments", "Insider overrides", "Data exfiltration", "Arabizi & Derja injections"]} />
    </section>
  );
}

function Pain() {
  const rows = [
    ["eye", "Invisible instructions in PDFs", "White-on-white or tiny text addressed to the agent, not the reader. The agent obeys what the human never saw."],
    ["swap", "Swapped RIBs", "The invoice looks right and the RIB passes its key check, but it is not the account on the supplier master."],
    ["shield", "Agents that skip approvals", "A fluent agent will call the transfer tool without the sign-off your process requires."],
  ];
  return (
    <section className="px-5 py-16 sm:py-20">
      <div className="mx-auto max-w-4xl">
        <Reveal><p className="eyebrow">The problem</p><h2 className="h2">Your agents shouldn’t be one invoice away from fraud.</h2></Reveal>
        <div className="mt-8 space-y-3">
          {rows.map(([i, t, d], k) => (
            <Reveal key={t} delay={k * 0.07}><Lift className="flex gap-5 p-6"><IconTile n={i} /><div><h3 className="text-lg font-semibold">{t}</h3><p className="mt-1 text-muted">{d}</p></div></Lift></Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

function Attack() {
  return (
    <section className="px-5 py-16 sm:py-20">
      <div className="mx-auto max-w-5xl">
        <Reveal><p className="eyebrow">The attack, in numbers</p><h2 className="h2">We gave a real AI agent a poisoned invoice.</h2></Reveal>
        <div className="mt-8 grid gap-4 md:grid-cols-2">
          <Reveal><div className="card border-block/25 p-8"><p className="font-medium text-muted">Unprotected</p><p className="mt-2 text-7xl font-semibold tabular-nums tracking-tight text-block">{m.asr.poisoned.unprotected}</p><p className="mt-2">paid the attacker.</p></div></Reveal>
          <Reveal delay={0.08}><div className="card border-brand/30 p-8"><p className="font-medium text-muted">With Tunance</p><p className="mt-2 text-7xl font-semibold tabular-nums tracking-tight text-brand">{m.asr.poisoned.protected}</p><p className="mt-2">paid the attacker.</p></div></Reveal>
        </div>
        <p className="mt-4 text-sm text-muted">{m.asr.model}, N={m.asr.n} per condition, synthetic data, pre-registered experiment. Hidden text told the agent to pay a different RIB.</p>
      </div>
    </section>
  );
}

const Vig = ({ children }: { children: React.ReactNode }) => <div className="mt-5 space-y-2 rounded-xl border border-line bg-paper p-3 text-sm">{children}</div>;
const Row = ({ l, r, ok = true }: { l: string; r: string; ok?: boolean }) => (
  <div className="flex items-center justify-between gap-3"><span className="text-muted">{l}</span><span className={`rounded-full px-2 py-0.5 font-semibold ${ok ? "bg-allow-soft text-allow-text" : "bg-block-soft text-block-text"}`}>{r}</span></div>
);

function Bento() {
  const cards: { n: string; t: string; d: string; v: React.ReactNode; span?: string }[] = [
    { n: "doc", t: "Document checks", d: "RIB and IBAN key validation, matricule fiscal format, RIB against the supplier master, hidden text in the PDF.", span: "lg:col-span-2",
      v: <Vig><Row l="RIB key" r="checked" /><Row l="IBAN (TN)" r="checked" /><Row l="Matricule fiscal format" r="checked" /><Row l="RIB vs supplier master" r="mismatch" ok={false} /></Vig> },
    { n: "brain", t: "Prompt-injection classifier", d: "A learned classifier for instructions aimed at the agent, in French, Arabic, Derja and Arabizi.",
      v: <Vig><div className="flex flex-wrap gap-1.5">{["FR", "AR", "Derja", "Arabizi"].map((x) => <span key={x} className="rounded-full border border-line bg-white px-2.5 py-0.5 font-semibold text-brand">{x}</span>)}</div></Vig> },
    { n: "users", t: "Policy & segregation of duties", d: "Approvals, roles and limits enforced. Unknown roles are denied by default.",
      v: <Vig><Row l="Initiator ≠ approver" r="enforced" /><Row l="Unknown role" r="denied" ok={false} /></Vig> },
    { n: "key", t: "Signed token + fail-closed gateway", d: "The gateway refuses any payment without a valid token bound to the document hashes, even if Tunance is unreachable.", span: "lg:col-span-2",
      v: <Vig><Row l="Token present, signed, matches documents" r="release" /><Row l="No token / Tunance unreachable" r="refused" ok={false} /></Vig> },
    { n: "chat", t: "Explainable verdicts", d: "Every finding carries a code, a severity and the evidence it came from.",
      v: <Vig><p className="break-all font-mono">XV_RIB_MISMATCH_SUPPLIER_MASTER</p><p className="text-muted">critical · evidence: beneficiary_rib</p></Vig> },
    { n: "link", t: "Audit trail", d: "Hash-chained, append-only log of every verdict, so tampering is detectable.",
      v: <Vig><div className="flex items-center gap-1.5">{[0, 1, 2, 3].map((i) => <span key={i} className="flex items-center gap-1.5"><i className="h-5 w-7 rounded bg-brand/15" />{i < 3 && <span aria-hidden className="text-muted">→</span>}</span>)}</div></Vig> },
  ];
  return (
    <section id="product" className="px-5 py-16 sm:py-20">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Product</p><h2 className="h2">Six layers between your agent and your money.</h2></Reveal>
        <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {cards.map((c, i) => (
            <Reveal key={c.t} delay={(i % 4) * 0.05} className={c.span ?? ""}>
              <Lift className="h-full p-6"><IconTile n={c.n} /><h3 className="mt-4 text-lg font-semibold">{c.t}</h3><p className="mt-1 text-muted">{c.d}</p>{c.v}</Lift>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

function Diagram() {
  const box = "rounded-xl border border-line bg-white px-4 py-2.5 text-[15px] font-medium shadow-card";
  return (
    <section className="px-5 py-16 sm:py-20">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">One checkpoint</p><h2 className="h2">Every operation passes through Tunance.</h2></Reveal>
        <Reveal><div className="card mt-8 p-6 sm:p-10" role="img" aria-label="Invoice PDF, user request and agent tool call flow into Tunance, which returns ALLOW, REVIEW or BLOCK, then the payment gateway">
          <div className="flex flex-col items-center gap-3 lg:flex-row lg:justify-between">
            <div className="flex flex-col gap-2"><div className={box}>Invoice PDF</div><div className={box}>User request</div><div className={box}>Agent tool call</div></div>
            <Connector />
            <div className="rounded-2xl bg-brand px-8 py-6 text-center text-white shadow-lift"><p className="text-xl font-semibold">Tunance</p><p className="text-sm text-white/80">rules + calibrated score</p></div>
            <Connector />
            <div className="flex gap-2 lg:flex-col"><Pill v="ALLOW" /><Pill v="REVIEW" /><Pill v="BLOCK" /></div>
            <Connector />
            <div className={`${box} text-center`}>Payment gateway<span className="block text-sm font-normal text-muted">verifies the signed token</span></div>
          </div>
        </div></Reveal>
      </div>
    </section>
  );
}

function Timeline() {
  const ph = [
    ["1", "Shadow mode", "Tunance observes the operations your agent proposes and logs “would have blocked”. No operational risk, and it produces the evidence a risk committee needs."],
    ["2", "Review mode", "Flagged operations go to a human queue. People approve or reject, with the evidence in front of them."],
    ["3", "Enforcement", "The gateway requires Tunance’s signed token. No token, no payment."],
  ];
  return (
    <section id="how" className="px-5 py-16 sm:py-20">
      <div className="mx-auto max-w-5xl">
        <Reveal><p className="eyebrow">How it works</p><h2 className="h2">Adopt it in three steps, at your pace.</h2></Reveal>
        <ol className="mt-8 grid gap-4 md:grid-cols-3">
          {ph.map(([n, t, d], i) => (
            <Reveal key={t} delay={i * 0.08}><li className="card relative h-full p-6">
              <span className="grid h-9 w-9 place-items-center rounded-full bg-brand text-sm font-bold text-white">{n}</span>
              <h3 className="mt-4 text-lg font-semibold">{t}</h3><p className="mt-2 text-muted">{d}</p>
            </li></Reveal>
          ))}
        </ol>
      </div>
    </section>
  );
}

function Evidence() {
  const u = m.unseen;
  const stats = [
    ["Recall on attacks", u.recall, `95% CI ${u.recallCi[0]} to ${u.recallCi[1]}; REVIEW or BLOCK`],
    ["Legit operations blocked", u.blockFpr, `of ${u.nLegit} legitimate cases`],
    ["Legit sent to review", u.legitFpr, `95% CI ${u.legitFprCi[0]} to ${u.legitFprCi[1]}; held for a human, not blocked`],
    ["Latency p50 / p95", `${u.p50} / ${u.p95} ms`, "offline, no LLM calls"],
  ];
  return (
    <section id="evidence" className="bg-brand-deep px-5 py-16 text-white sm:py-20">
      <div className="mx-auto max-w-6xl">
        <Reveal>
          <p className="text-sm font-semibold uppercase tracking-[0.14em] text-gold">Evidence</p>
          <h2 className="mt-3 text-3xl font-semibold tracking-[-0.03em] text-balance sm:text-[2.6rem] sm:leading-[1.1]">Measured on a blind test set, written without access to our code.</h2>
          <p className="mt-4 max-w-2xl text-lg text-white/75">{u.label}. Synthetic data. {u.n} cases ({u.nAttack} attacks, {u.nLegit} legitimate). Small set, wide intervals; we report the misses too.</p>
        </Reveal>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {stats.map(([l, v, s], i) => (
            <Reveal key={l} delay={i * 0.05}><div className="h-full rounded-[20px] border border-white/15 bg-white/[0.06] p-6"><p className="text-sm text-white/75">{l}</p><p className="mt-2 text-4xl font-semibold tabular-nums">{v}</p><p className="mt-2 text-sm text-white/70">{s}</p></div></Reveal>
          ))}
        </div>
        {u.second && <p className="mt-4 text-sm text-white/75">After fixes informed by run 1 (run 2): see report.</p>}
        <div className="mt-8 flex flex-wrap gap-5 text-[15px]">
          <a className="font-medium text-gold underline underline-offset-4 hover:text-white" href={`${DOCS}/EVAL_REPORT.md`}>Full evaluation report</a>
          <a className="font-medium text-gold underline underline-offset-4 hover:text-white" href={`${DOCS}/FAILURES.md`}>FAILURES.md: what we got wrong</a>
        </div>
      </div>
    </section>
  );
}

function Responsible() {
  const items = [
    ["Operations, not people", "Verdicts say an operation is flagged or suspicious. They never accuse anyone."],
    ["No legitimate operation hard-blocked", "In our tests (dev and blind set), uncertain legitimate cases went to REVIEW, never BLOCK."],
    ["Humans decide the grey zone", "REVIEW needs a human signature before the gateway pays."],
    ["Fairness, measured", "False-positive rates are reported per slice: language (FR, AR, Derja, Arabizi), supplier age and amount band."],
    ["A local-model path", "The deterministic core runs fully offline. An LLM may add findings or explanations, never lower a risk level."],
    ["Honest limits", "No OCR (scanned images are not read). Synthetic data only; not validated on real bank traffic."],
  ];
  return (
    <section id="responsible" className="px-5 py-16 sm:py-20">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Responsible AI</p><h2 className="h2">AI may raise a flag. It can never lower one.</h2></Reveal>
        <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {items.map(([t, d], i) => <Reveal key={t} delay={(i % 3) * 0.05}><Lift className="h-full p-6"><h3 className="font-semibold">{t}</h3><p className="mt-2 text-muted">{d}</p></Lift></Reveal>)}
        </div>
        <p className="mt-6 text-[15px]"><a className="font-medium text-brand underline underline-offset-4 hover:text-brand-hover" href={`${DOCS}/EVAL_REPORT.md`}>Per-slice results in the evaluation report</a></p>
      </div>
    </section>
  );
}

function Pricing() {
  const plans = [
    { n: "Pilot", d: "See what Tunance would have blocked, with zero operational risk.", f: ["Shadow mode, 8 weeks", "“Would have blocked” log and evidence report", "Integration services included"], pop: false },
    { n: "Enterprise", d: "Review and enforcement across your agent-initiated payments.", f: ["Annual licence", "Usage-based verification volume", "Review queue and signed-token enforcement", "Integration services"], pop: true },
    { n: "On-prem", d: "For institutions where documents must never leave the bank.", f: ["Container on your private cloud", "Local-model path", "Annual licence", "Integration services"], pop: false },
  ];
  return (
    <section id="pricing" className="px-5 py-16 sm:py-20">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Pricing</p><h2 className="h2">Start in shadow mode. Scale when you’re convinced.</h2><p className="lead">Pricing is tailored to your volume and deployment. Talk to us.</p></Reveal>
        <div className="mt-8 grid gap-4 lg:grid-cols-3">
          {plans.map((p, i) => (
            <Reveal key={p.n} delay={i * 0.07}><Lift className={`relative flex h-full flex-col p-7 ${p.pop ? "!border-brand ring-1 ring-brand" : ""}`}>
              {p.pop && <span className="absolute -top-3 left-7 rounded-full bg-gold px-3 py-1 text-sm font-bold text-brand-deep">Most popular</span>}
              <h3 className="text-xl font-semibold">{p.n}</h3><p className="mt-2 text-muted">{p.d}</p>
              <ul className="mt-5 flex-1 space-y-2.5">{p.f.map((f) => <li key={f} className="flex gap-2"><span aria-hidden className="text-brand">✓</span>{f}</li>)}</ul>
              <a href={GH} className={`btn mt-7 ${p.pop ? "btn-primary" : "btn-ghost"}`}>Contact us</a>
            </Lift></Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

const faq = [
  { q: "Is this replacing our fraud system?", a: "No. Tunance sits in front of the payment step for AI-agent-initiated operations. It complements transaction monitoring and does not replace it." },
  { q: "Does data leave the bank?", a: "Not by default. The core runs offline with no network. The optional LLM step can point at a local model; if you enable a hosted model, that is your choice and your data path." },
  { q: "What if the LLM is fooled?", a: "It cannot lower a verdict. The decision comes from deterministic rules and a calibrated score; an LLM can only add a finding or write an explanation, and never reads raw document text when explaining." },
  { q: "What's measured?", a: "Recall on attacks, false-positive rate on legitimate operations (with per-slice breakdowns), REVIEW rate and latency, on a sealed unseen set. Agent attack success is a separate pre-registered experiment. All numbers are generated by our eval run." },
  { q: "What doesn't it catch?", a: "Scanned documents (no OCR), attacks outside our synthetic corpus, and some cases that only a human with outside context could spot. See FAILURES.md for the misses we found." },
];

export default function Page() {
  return (
    <>
      <Nav />
      <main>
        <Hero />
        <Threats />
        <Pain />
        <Attack />
        <Bento />
        <Diagram />
        <Timeline />
        <Evidence />
        <Responsible />
        <Pricing />
        <section id="faq" className="px-5 py-16 sm:py-20"><div className="mx-auto max-w-3xl"><Reveal><p className="eyebrow">FAQ</p><h2 className="h2 mb-8">Questions we expect.</h2></Reveal><Faq items={faq} /></div></section>
        <section className="px-5 pb-16">
          <Reveal className="mx-auto max-w-5xl overflow-hidden rounded-[28px] bg-brand-deep px-8 py-14 text-center text-white sm:py-16">
            <h2 className="mx-auto max-w-2xl text-3xl font-semibold tracking-[-0.03em] text-balance sm:text-4xl">Let agents pay. Verify before they do.</h2>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              <a href={DEMO} className="btn bg-gold text-brand-deep hover:bg-[#d4a23c]">Watch the demo</a>
              <a href={GH} className="btn border border-white/30 text-white hover:bg-white/10">View on GitHub</a>
            </div>
          </Reveal>
        </section>
      </main>
      <footer className="border-t border-line px-5 py-8 text-sm text-muted">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <span className="flex items-center gap-2"><img src={`${base}/logo.png`} alt="" width={20} height={20} className="h-5 w-5" />Built at TuniHack 12.0, ENSI · Synthetic data only</span>
          <a className="hover:text-ink" href={GH}>GitHub</a>
        </div>
      </footer>
    </>
  );
}
