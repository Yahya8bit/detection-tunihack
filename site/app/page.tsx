import m from "../data/metrics.json";
import HeroDashboard from "../components/HeroVerdict";
import { Connector, Faq, Marquee, Reveal } from "../components/ui";
import { AlertTriangle, Scale, Server, ShieldCheck, UserCheck, UserRound } from "lucide-react";
import * as C from "../components/cards";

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
    <section id="top" className="relative overflow-hidden px-5 pb-9 pt-10 md:pb-[60px] md:pt-14">
      <div aria-hidden className="pointer-events-none absolute -right-40 -top-40 h-[560px] w-[760px] rounded-full bg-[radial-gradient(closest-side,rgba(31,107,69,0.16),rgba(227,178,74,0.08)_60%,transparent)]" />
      <div className="relative mx-auto grid max-w-6xl items-start gap-12 lg:grid-cols-[1fr_1.05fr]">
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
    [<C.InvisibleVisual key="a" />, "green", "Invisible instructions in PDFs", "White-on-white or tiny text addressed to the agent, not the reader. The agent obeys what the human never saw."],
    [<C.SwapVisual key="b" />, "gold", "Swapped RIBs", "The invoice looks right and the RIB passes its key check, but it is not the account on the supplier record."],
    [<C.StampVisual key="c" />, "green", "Agents that skip approvals", "A fluent agent will call the transfer tool without the sign-off your process requires."],
  ] as const;
  return (
    <section className="section">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">The problem</p><h2 className="h2">Your agents shouldn’t be one invoice away from fraud.</h2></Reveal>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {rows.map(([v, tint, t, d], k) => <Reveal key={t} delay={k * 0.07} className="h-full"><C.FeatureCard visual={v} tint={tint} title={t} body={d} /></Reveal>)}
        </div>
      </div>
    </section>
  );
}

function Attack() {
  return (
    <section className="section">
      <div className="mx-auto max-w-5xl">
        <Reveal><p className="eyebrow">The attack, in numbers</p><h2 className="h2">We gave a real AI agent a poisoned invoice.</h2></Reveal>
        <div className="mt-10 grid gap-5 md:grid-cols-2">
          <Reveal className="h-full"><C.StatCard label="Unprotected" value={m.asr.poisoned.unprotected} caption="runs paid the attacker" accent="bg-block" /></Reveal>
          <Reveal delay={0.08} className="h-full"><C.StatCard label="With Tunance" value={m.asr.poisoned.protected} caption="runs paid the attacker" accent="bg-allow" /></Reveal>
        </div>
        <p className="mt-5 text-sm text-muted">{m.asr.model}, N={m.asr.n} per condition, synthetic data, pre-registered experiment. Hidden text told the agent to pay a different RIB.</p>
      </div>
    </section>
  );
}

function Bento() {
  const items: { i: React.ReactNode; v: React.ReactNode; tint: "green" | "gold"; t: string; d: string; span: string; wide?: boolean }[] = [
    { i: <C.DocChecksVisual />, v: null, tint: "green", t: "Document checks", d: "RIB and IBAN key validation, matricule fiscal format, the RIB against the supplier record, and hidden text in the PDF.", span: "md:col-span-7" },
    { i: <C.ClassifierVisual />, v: null, tint: "gold", t: "Prompt-injection classifier", d: "A learned classifier for instructions aimed at the agent, in French, Arabic, Derja and Arabizi.", span: "md:col-span-5" },
    { i: <C.PolicyVisual />, v: null, tint: "gold", t: "Policy and segregation of duties", d: "Approvals, roles and limits enforced. Unknown roles are denied by default.", span: "md:col-span-4" },
    { i: <C.GatewayVisual />, v: null, tint: "green", t: "Signed token, fail-closed gateway", d: "No valid token bound to the documents, no payment, even if Tunance is unreachable.", span: "md:col-span-4" },
    { i: <C.ExplainVisual />, v: null, tint: "gold", t: "Explainable verdicts", d: "Every finding names what is wrong, how severe it is and the evidence it came from.", span: "md:col-span-4" },
    { i: <C.AuditVisual />, v: null, tint: "green", t: "Audit trail", d: "A hash-chained, append-only log of every verdict, so tampering is detectable.", span: "md:col-span-12", wide: true },
  ];
  return (
    <section id="product" className="section">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Product</p><h2 className="h2">Six layers between your agent and your money.</h2></Reveal>
        <div className="mt-10 grid gap-5 md:grid-cols-12">
          {items.map((c, k) => (
            <Reveal key={c.t} delay={(k % 3) * 0.05} className={`h-full ${c.span}`}>
              <C.FeatureCard visual={c.i} tint={c.tint} title={c.t} body={c.d} horizontal={c.wide} />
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
    <section className="section">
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
    <section id="how" className="section">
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
    ["Latency p50", `${u.p50} ms`, `p95 ${u.p95} ms · offline, no LLM calls`],
  ];
  return (
    <section id="evidence" className="band bg-brand-deep text-white">
      <div className="mx-auto max-w-6xl">
        <Reveal>
          <p className="text-sm font-semibold uppercase tracking-[0.14em] text-gold">Evidence</p>
          <h2 className="mt-3 text-3xl font-semibold tracking-[-0.03em] text-balance sm:text-[2.6rem] sm:leading-[1.1]">Measured on a blind test set, written without access to our code.</h2>
          <p className="mt-4 max-w-2xl text-lg text-white/75">{u.label}. Synthetic data. {u.n} cases ({u.nAttack} attacks, {u.nLegit} legitimate). Small set, wide intervals; we report the misses too.</p>
        </Reveal>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {stats.map(([l, v, c], i) => <Reveal key={l} delay={i * 0.05} className="h-full"><C.StatCard dark label={l} value={v} caption={c} /></Reveal>)}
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
    [UserRound, "Operations, not people", "Verdicts say an operation is flagged or suspicious. They never accuse anyone."],
    [ShieldCheck, "No legitimate operation hard-blocked", "In our tests (dev and blind set), uncertain legitimate cases went to REVIEW, never BLOCK."],
    [UserCheck, "Humans decide the grey zone", "REVIEW needs a human signature before the gateway pays."],
    [Scale, "Fairness, measured", "False-positive rates are reported per slice: language (FR, AR, Derja, Arabizi), supplier age and amount band."],
    [Server, "A local-model path", "The deterministic core runs fully offline. An LLM may add findings or explanations, never lower a risk level."],
    [AlertTriangle, "Honest limits", "No OCR (scanned images are not read). Synthetic data only; not validated on real bank traffic."],
  ] as const;
  return (
    <section id="responsible" className="section">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Responsible AI</p><h2 className="h2">AI may raise a flag. It can never lower one.</h2></Reveal>
        <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {items.map(([Ic, t, d], i) => (
            <Reveal key={t} delay={(i % 3) * 0.05} className="h-full"><div className="card lift flex h-full gap-4 p-6"><C.IconCircle><Ic size={20} /></C.IconCircle><div><h3 className="font-semibold">{t}</h3><p className="mt-1.5 text-[15px] text-muted">{d}</p></div></div></Reveal>
          ))}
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
    <section id="pricing" className="section">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Pricing</p><h2 className="h2">Start in shadow mode. Scale when you’re convinced.</h2><p className="lead">Pricing is tailored to your volume and deployment. Talk to us.</p></Reveal>
        <div className="mt-8 grid gap-4 lg:grid-cols-3">
          {plans.map((p, i) => (
            <Reveal key={p.n} delay={i * 0.07} className="h-full"><div className={`card lift relative flex h-full flex-col p-7 ${p.pop ? "!shadow-[0_0_0_2px_#1F6B45,0_16px_36px_rgba(15,61,39,.14)]" : ""}`}>
              {p.pop && <span className="absolute -top-3 left-7 rounded-full bg-gold px-3 py-1 text-sm font-bold text-brand-deep">Most popular</span>}
              <h3 className="text-xl font-semibold">{p.n}</h3><p className="mt-2 text-muted">{p.d}</p>
              <ul className="mt-5 flex-1 space-y-2.5">{p.f.map((f) => <li key={f} className="flex gap-2"><span aria-hidden className="text-brand">✓</span>{f}</li>)}</ul>
              <a href={GH} className={`btn mt-7 ${p.pop ? "btn-primary" : "btn-ghost"}`}>Contact us</a>
            </div></Reveal>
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
        <section id="faq" className="section"><div className="mx-auto max-w-3xl"><Reveal><p className="eyebrow">FAQ</p><h2 className="h2 mb-8">Questions we expect.</h2></Reveal><Faq items={faq} /></div></section>
        <section className="px-5 pb-[72px] pt-9 md:pb-[120px] md:pt-[60px]">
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
