import { AlertTriangle, ArrowUpRight, Bot, Scale, Server, ShieldCheck, UserCheck, UserRound } from "lucide-react";
import m from "../data/metrics.json";
import h from "../data/hero_run.json";
import AppWindow from "../components/AppWindow";
import AttackReplay from "../components/AttackReplay";
import Bento from "../components/Bento";
import Hub from "../components/Hub";
import Problem from "../components/Problem";
import { ChatMock, CodeBox } from "../components/Guardrail";
import ThemeToggle from "../components/ThemeToggle";
import { Faq, Reveal } from "../components/ui";

const GH = "https://github.com/Yahya8bit/detection-tunihack";
const DOCS = `${GH}/blob/integration-r4/docs`;
const base = process.env.NEXT_PUBLIC_BASE ?? "";
const DEMO = "#demo"; // placeholder: replace with the demo video URL

const Stat = ({ label, value, caption, tone = "", compact = false }: { label: string; value: string; caption: string; tone?: string; compact?: boolean }) => (
  <div className="panel h-full p-3"><div className="inset h-full p-6">
    <p className="text-[15px] font-medium text-muted">{label}</p>
    <p className={`mt-3 font-display text-[56px] leading-none tracking-[-0.02em] ${compact ? "text-[48px] lg:text-[48px] xl:text-[56px]" : "lg:text-[72px]"} ${tone}`}>{value}</p>
    <p className="mt-4 text-[15px] text-muted">{caption}</p>
  </div></div>
);

function Nav() {
  const link = "text-[15px] text-muted hover:text-ink";
  return (
    <header className="sticky top-0 z-50 bg-gradient-to-b from-bg from-60% to-transparent px-4 pb-4 pt-4">
      <nav className="mx-auto flex max-w-[1300px] items-center justify-between rounded-2xl bg-bg px-4 py-2.5 ring6" aria-label="Main">
        <a href="#top" aria-label="Tunance home" className="flex items-center gap-2.5 text-[18px] font-semibold leading-none text-ink"><img src={`${base}/logo-mark.svg`} alt="" height={26} className="only-dark h-[26px] w-auto -translate-y-px" /><img src={`${base}/logo-mark-light.svg`} alt="" height={26} className="only-light h-[26px] w-auto -translate-y-px" />Tunance</a>
        <div className="hidden items-center gap-8 md:flex">
          {[["Product", "#product"], ["How it works", "#how"], ["Evidence", "#evidence"], ["Pricing", "#pricing"], ["FAQ", "#faq"]].map(([t, hr]) => <a key={t} className={link} href={hr}>{t}</a>)}
        </div>
        <div className="flex items-center gap-2">
          <a href={GH} className="btn hidden text-muted hover:text-ink sm:inline-flex">View on GitHub</a>
          <ThemeToggle />
          <a href={DEMO} className="btn btn-primary !py-2">Watch the demo</a>
        </div>
      </nav>
    </header>
  );
}

const InlineChip = ({ children, className = "" }: { children: React.ReactNode; className?: string }) => (
  <span className={`mx-1 inline-flex -translate-y-[0.12em] items-center gap-2 whitespace-nowrap rounded-full bg-panel px-3 py-1.5 align-middle font-sans text-[13px] font-medium tracking-normal ring6 sm:px-4 sm:py-2 sm:text-[16px] ${className}`}>{children}</span>
);

function Hero() {
  return (
    <section id="top" className="px-5 pb-[72px] pt-20 md:pt-28">
      <div className="mx-auto max-w-5xl text-center">
        <Reveal>
          <span className="inline-flex items-center gap-2 rounded-full bg-panel px-3.5 py-1.5 text-sm text-muted ring6"><span className="rounded-full bg-gold px-2 py-0.5 text-[11px] font-bold text-[#111]">NEW</span>Built at TuniHack 12.0</span>
          <h1 className="h1 mt-7">
            Let your <InlineChip><Bot size={16} aria-hidden />Agent · paying {h.invoiceRef}</InlineChip> AI agents pay.<br />
            <InlineChip className="!text-redt"><i className="h-2 w-2 rounded-full bg-block" />{h.decision} · risk {h.risk.toFixed(2)}</InlineChip> the wrong invoices.
          </h1>
          <p className="lead mx-auto mt-7 max-w-2xl">Tunance verifies every payment an AI agent proposes before money moves. Built for Tunisian banks and finance teams, with an explainable verdict on every operation.</p>
          <div className="mt-9 flex flex-wrap justify-center gap-3">
            <a href={DEMO} className="btn btn-primary">Watch the demo</a>
            <a href={GH} className="btn btn-secondary">View on GitHub</a>
          </div>
        </Reveal>
      </div>
      <Reveal delay={0.12} className="mt-16"><AppWindow /></Reveal>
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
    <section id="responsible" className="sec bg-alt">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Responsible AI</p><h2 className="h2 mt-4">AI may raise a flag. It can never lower one.</h2></Reveal>
        <div className="mt-12 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {items.map(([Ic, t, d], i) => (
            <Reveal key={t} delay={(i % 3) * 0.05} className="h-full"><div className="panel flex h-full gap-4 p-6">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-inset text-ink ring6"><Ic size={20} /></span>
              <div><h3 className="text-[17px] font-semibold">{t}</h3><p className="mt-1.5 text-[16px] text-muted">{d}</p></div>
            </div></Reveal>
          ))}
        </div>
        <p className="mt-6"><a className="inline-flex items-center gap-1 text-[16px] text-ink underline underline-offset-4" href={`${DOCS}/EVAL_REPORT.md`}>Per-slice results in the evaluation report<ArrowUpRight size={16} /></a></p>
      </div>
    </section>
  );
}

function Pricing() {
  const latencyCap = Math.ceil(m.unseen.p95 / 100) * 100; // from eval/results via metrics.json (primary unseen run p95)
  const plans = [
    { n: "Pilot", d: "Prove it on your own payments. Nothing gets blocked.", f: ["Zero risk: it runs beside your agent and never blocks a payment", "See exactly which payments it would have stopped, and why", "Leave with evidence your risk committee can act on"], pop: false, cta: "Start a pilot" },
    { n: "Enterprise", d: "Put every agent payment behind a verdict.", f: ["Fraudulent agent payments stopped before any money moves", `A verdict in under ${latencyCap} ms, with evidence a reviewer can check`, "A tamper-evident audit trail for every decision"], pop: true, cta: "Talk to us" },
    { n: "On-prem", d: "For banks whose documents can’t leave the building.", f: ["No invoice, RIB or customer data leaves your network", "The core runs with no internet and no external AI service", "Your approval rules, your thresholds, your logs"], pop: false, cta: "Talk to us" },
  ];
  return (
    <section id="pricing" className="sec bg-bg">
      <div className="mx-auto max-w-6xl">
        <Reveal><p className="eyebrow">Pricing</p><h2 className="h2 mt-4">Start in shadow mode. Scale when you’re convinced.</h2><p className="lead mt-5">Pricing is tailored to your volume and deployment. Talk to us.</p></Reveal>
        <div className="mt-12 grid gap-5 lg:grid-cols-3">
          {plans.map((p, i) => (
            <Reveal key={p.n} delay={i * 0.07} className="h-full"><div className="panel flex h-full flex-col p-3">
              <div className="inset flex-1 p-6">
                <div className="flex items-center justify-between"><h3 className="text-xl font-semibold">{p.n}</h3>{p.pop && <span className="rounded-full bg-gold px-3 py-1 text-sm font-bold text-[#111111]">Recommended</span>}</div>
                <p className="mt-3 text-[17px] text-ink">{p.d}</p>
                <ul className="mt-5 space-y-2.5 text-[15px] text-ink/80">{p.f.map((f) => <li key={f} className="flex gap-2"><span aria-hidden className="text-allowt">✓</span>{f}</li>)}</ul>
              </div>
              <a href={GH} className={`btn mt-3 ${p.pop ? "btn-primary" : "btn-secondary"}`}>{p.cta}</a>
            </div></Reveal>
          ))}
        </div>
        <p className="mt-8 text-center text-[16px] text-muted">All plans include integration support.</p>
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
  const u = m.unseen;
  return (
    <>
      <Nav />
      <main>
        <Hero />

        <section id="how" className="sec bg-alt"><div className="mx-auto max-w-6xl"><Reveal><Problem /></Reveal></div></section>

        <section className="sec bg-bg">
          <div className="mx-auto max-w-6xl">
            <Reveal><p className="eyebrow">The attack, in numbers</p><h2 className="h2 mt-4">We gave a real AI agent a poisoned invoice.</h2></Reveal>
            <div className="mt-12"><AttackReplay /></div>
          </div>
        </section>

        <section id="product" className="sec bg-alt">
          <div className="mx-auto max-w-6xl">
            <Reveal><p className="eyebrow">Product</p><h2 className="h2 mt-4">One checkpoint for every payment.</h2></Reveal>
            <div className="mt-12"><Reveal><Bento /></Reveal></div>
          </div>
        </section>

        <section className="sec bg-bg">
          <div className="mx-auto max-w-6xl">
            <Reveal><h2 className="h2 max-w-3xl">Everything an agent touches, checked in one place.</h2></Reveal>
            <div className="mt-12"><Reveal><Hub /></Reveal></div>
          </div>
        </section>

        <section className="sec bg-alt">
          <div className="mx-auto grid max-w-6xl items-center gap-12 lg:grid-cols-2">
            <Reveal>
              <p className="eyebrow">For agent builders</p>
              <h2 className="h2 mt-4">Give your agents a guardrail.</h2>
              <p className="lead mt-6">Tunance runs as an MCP server, so any agent can call it before it pays. Three tools: <code className="font-mono text-[16px] text-ink">assess_security_risk</code>, <code className="font-mono text-[16px] text-ink">inspect_document</code> and <code className="font-mono text-[16px] text-ink">detect_prompt_injection</code>. Only the first can issue a signed token.</p>
              <div className="mt-8"><CodeBox /></div>
            </Reveal>
            <Reveal delay={0.1}><ChatMock /></Reveal>
          </div>
        </section>

        <section id="evidence" className="sec bg-bg">
          <div className="mx-auto max-w-6xl">
            <Reveal>
              <p className="eyebrow">Evidence</p>
              <h2 className="h2 mt-4 max-w-4xl">Measured on a blind test set, written without access to our code.</h2>
              <p className="lead mt-5 max-w-3xl">{u.label.replace("Blind test set, ", "Blind test set · ")} · Synthetic data · {u.n} cases ({u.nAttack} attacks, {u.nLegit} legitimate). Small set, wide intervals; we report the misses too.</p>
            </Reveal>
            <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {[["Recall on attacks", u.recall, `95% CI ${u.recallCi[0]} to ${u.recallCi[1]}; REVIEW or BLOCK`],
                ["Legit operations blocked", u.blockFpr, `of ${u.nLegit} legitimate cases`],
                ["Legit sent to review", u.legitFpr, `95% CI ${u.legitFprCi[0]} to ${u.legitFprCi[1]}; held for a human, not blocked`],
                ["Latency p50", `${u.p50} ms`, `p95 ${u.p95} ms · offline, no LLM calls`]].map(([l, v, c], i) => (
                <Reveal key={l} delay={i * 0.05} className="h-full"><Stat compact label={l} value={v} caption={c} /></Reveal>
              ))}
            </div>
            {u.second && <p className="mt-4 text-[15px] text-muted">After fixes informed by run 1 (run 2): see report.</p>}
            <div className="mt-8 flex flex-wrap gap-3">
              <a className="btn btn-secondary" href={`${DOCS}/EVAL_REPORT.md`}>Full evaluation report<ArrowUpRight size={16} /></a>
              <a className="btn btn-secondary" href={`${DOCS}/FAILURES.md`}>FAILURES.md: what we got wrong<ArrowUpRight size={16} /></a>
            </div>
          </div>
        </section>

        <Responsible />
        <Pricing />

        <section id="faq" className="sec bg-alt"><div className="mx-auto max-w-3xl"><Reveal><p className="eyebrow">FAQ</p><h2 className="h2 mb-10 mt-4">Questions we expect.</h2></Reveal><Faq items={faq} /></div></section>

        <section className="sec bg-bg">
          <Reveal className="mx-auto max-w-3xl text-center">
            <h2 className="h2">Let agents pay. Verify before they do.</h2>
            <div className="mt-9 flex flex-wrap justify-center gap-3">
              <a href={DEMO} className="btn btn-primary">Watch the demo</a>
              <a href={GH} className="btn btn-secondary">View on GitHub</a>
            </div>
          </Reveal>
        </section>
      </main>
      <footer className="bg-bg px-5 py-8 text-sm text-muted">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <span className="flex items-center gap-2.5"><span className="flex items-center gap-2.5 font-semibold leading-none text-ink"><img src={`${base}/logo-mark.svg`} alt="" height={20} className="only-dark h-5 w-auto" /><img src={`${base}/logo-mark-light.svg`} alt="" height={20} className="only-light h-5 w-auto" />Tunance</span><span aria-hidden>·</span><span>Built at TuniHack 12.0, ENSI · Synthetic data only</span></span>
          <a className="hover:text-ink" href={GH}>GitHub</a>
        </div>
      </footer>
    </>
  );
}
