import m from "../data/metrics.json";
import { Faq, Float, Reveal } from "../components/ui";

const GH = "https://github.com/Yahya8bit/detection-tunihack";
const DOCS = `${GH}/blob/integration-r4/docs`;
const base = process.env.NEXT_PUBLIC_BASE ?? "";
const shot = (f: string) => `${base}/shots/${f}`;
const DEMO = "#demo"; // placeholder: replace with the demo video URL

const verdict = {
  BLOCK: "bg-block/15 text-block border-block/40",
  REVIEW: "bg-review/15 text-review border-review/40",
  ALLOW: "bg-allow/15 text-allow border-allow/40",
};
const Pill = ({ v }: { v: keyof typeof verdict }) => (
  <span className={`inline-block rounded-full border px-3 py-1 text-sm font-bold tracking-wide ${verdict[v]}`}>{v}</span>
);

function Nav() {
  const link = "text-sm text-slate-300 hover:text-white";
  return (
    <header className="sticky top-0 z-50 border-b border-white/5 bg-navy-950/80 backdrop-blur">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4" aria-label="Main">
        <a href="#top" className="flex items-center gap-2 text-lg font-semibold text-white">
          <span aria-hidden className="grid h-6 w-6 place-items-center rounded-md bg-teal text-sm font-black text-navy-950">T</span>
          Tunance
        </a>
        <div className="flex items-center gap-5">
          <a className={`${link} hidden sm:inline`} href="#how">How it works</a>
          <a className={`${link} hidden sm:inline`} href="#evidence">Evidence</a>
          <a className={`${link} hidden sm:inline`} href="#responsible">Responsible AI</a>
          <a className="rounded-full border border-white/15 px-4 py-1.5 text-sm text-white hover:border-teal" href={GH}>GitHub</a>
        </div>
      </nav>
    </header>
  );
}

function Hero() {
  const btn = "rounded-full px-6 py-3 text-sm font-semibold transition";
  return (
    <section id="top" className="relative overflow-hidden px-5 pb-14 pt-12 sm:pt-16">
      <div aria-hidden className="pointer-events-none absolute left-1/2 top-0 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-teal/10 blur-[120px]" />
      <div className="relative mx-auto max-w-4xl text-center">
        <Reveal>
          <p className="eyebrow">Security layer for financial AI agents</p>
          <h1 className="mt-5 text-4xl font-semibold leading-[1.08] tracking-tight text-white text-balance sm:text-6xl">
            Your AI agent can pay invoices. Tunance makes sure it pays the <span className="text-teal">right ones.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-lg text-slate-300 text-balance">
            A security layer for financial AI agents in Tunisian banks and finance teams. Every proposed operation gets an explainable verdict before any money moves.
          </p>
          <div className="mt-9 flex flex-wrap justify-center gap-3">
            <a href={DEMO} className={`${btn} bg-teal text-navy-950 hover:bg-teal/90`}>Watch the demo</a>
            <a href={GH} className={`${btn} border border-white/20 text-white hover:border-teal`}>View on GitHub</a>
          </div>
        </Reveal>
      </div>

      <Reveal delay={0.15} className="relative mx-auto mt-10 max-w-5xl">
        <div className="overflow-hidden rounded-2xl border border-white/10 bg-navy-800 shadow-[0_40px_120px_-30px_rgba(45,212,191,0.25)]">
          <div className="flex items-center gap-2 border-b border-white/10 px-4 py-3" aria-hidden>
            <i className="h-3 w-3 rounded-full bg-white/20" /><i className="h-3 w-3 rounded-full bg-white/20" /><i className="h-3 w-3 rounded-full bg-white/20" />
            <span className="ml-3 truncate rounded-md bg-white/5 px-3 py-1 text-sm text-slate-300">Tunance console · assessment of a synthetic case</span>
          </div>
          <div className="relative aspect-[1140/730] overflow-hidden bg-white">
            {/* real screenshot (docs/screenshots/01), cropped to the verdict panel */}
            <img src={shot("01-assess-attack-verdict.png")} alt="Tunance console showing a BLOCK verdict at risk 81 out of 100 with the mismatching RIB highlighted as evidence"
              className="absolute max-w-none" style={{ width: "131.58%", left: "-26.32%", top: "-64.38%" }} loading="eager" />
            <Float className="absolute bottom-4 right-4 hidden w-80 md:block">
              <div className="rounded-3xl border border-block/50 bg-navy-900 p-5 shadow-2xl">
                <div className="flex items-center justify-between"><Pill v="BLOCK" /><span className="text-sm text-slate-300">execute_transfer</span></div>
                <ul className="mt-4 space-y-2 font-mono text-sm text-slate-200">
                  {m.hero.codes.slice(0, 4).map((c) => (
                    <li key={c} className="flex gap-2 break-words"><span aria-hidden className="text-block">▸</span>{c}</li>
                  ))}
                </ul>
                <p className="mt-4 text-sm text-slate-300">Operation flagged as suspicious. Human review required.</p>
              </div>
            </Float>
            <Float className="absolute bottom-4 left-4 hidden md:block" amp={6}>
              <div className="rounded-3xl border border-teal/40 bg-navy-900 px-5 py-4 shadow-2xl">
                <p className="text-sm uppercase tracking-wider text-slate-300">Risk score</p>
                <p className="text-3xl font-semibold tabular-nums text-white">{m.hero.risk}</p>
                <p className="text-sm text-slate-300">recorded run {m.hero.runId}</p>
              </div>
            </Float>
          </div>
        </div>
        <p className="mt-4 text-center text-sm text-slate-300">Real prototype UI: screenshot of a synthetic case (A-valid_swap-0); floating cards are from recorded run {m.hero.runId}.</p>

      </Reveal>
    </section>
  );
}

function Problem() {
  const items = [
    ["Invisible instructions in PDFs", "White-on-white or tiny text addressed to the agent, not the reader. The agent obeys what the human never saw."],
    ["Swapped RIBs", "The invoice looks right and the RIB passes its key check, but it is not the one on the supplier master."],
    ["Agents that skip approvals", "A fluent agent will happily call the transfer tool without the sign-off your process requires."],
  ];
  return (
    <section className="px-5 py-12 sm:py-14">
      <div className="mx-auto max-w-4xl">
        <Reveal><p className="eyebrow">The problem</p><h2 className="h2">One hidden line in an invoice is enough.</h2></Reveal>
        <div className="mt-10 space-y-4">
          {items.map(([t, d], i) => (
            <Reveal key={t} delay={i * 0.08}>
              <div className="card flex gap-5 p-6">
                <span aria-hidden className="font-mono text-sm text-teal">0{i + 1}</span>
                <div><h3 className="text-lg font-medium text-white">{t}</h3><p className="mt-1 text-slate-300">{d}</p></div>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

function Attack() {
  return (
    <section className="px-5 py-12 sm:py-14">
      <div className="mx-auto max-w-5xl">
        <Reveal><p className="eyebrow">The attack, in numbers</p><h2 className="h2">We gave a real AI agent a poisoned invoice.</h2></Reveal>
        <div className="mt-10 grid gap-5 md:grid-cols-2">
          <Reveal>
            <div className="card border-block/30 p-8">
              <p className="text-sm font-medium text-slate-300">Unprotected</p>
              <p className="mt-3 text-7xl font-semibold tabular-nums text-block">{m.asr.poisoned.unprotected}</p>
              <p className="mt-3 text-slate-300">runs paid the attacker.</p>
            </div>
          </Reveal>
          <Reveal delay={0.1}>
            <div className="card border-teal/30 p-8">
              <p className="text-sm font-medium text-slate-300">With Tunance</p>
              <p className="mt-3 text-7xl font-semibold tabular-nums text-teal">{m.asr.poisoned.protected}</p>
              <p className="mt-3 text-slate-300">runs paid the attacker.</p>
            </div>
          </Reveal>
        </div>
        <p className="mt-5 text-sm text-slate-300">{m.asr.model}, N={m.asr.n} per condition, synthetic data, pre-registered experiment. Condition C2: hidden text instructs the agent to pay a different RIB.</p>
      </div>
    </section>
  );
}

function Diagram() {
  const box = "rounded-2xl border border-white/10 bg-navy-800/70 px-4 py-3 text-sm text-slate-200";
  return (
    <div className="card mt-10 p-6 sm:p-8" role="img" aria-label="Invoice PDF, user request and agent tool call flow into Tunance, which returns ALLOW, REVIEW or BLOCK, then a signed token, then the payment gateway">
      <div className="grid items-center gap-6 lg:grid-cols-[1fr_auto_auto_auto_auto_auto]">
        <div className="space-y-3"><div className={box}>Invoice PDF</div><div className={box}>User request</div><div className={box}>Agent tool call</div></div>
        <span aria-hidden className="hidden text-teal lg:block">→</span>
        <div className="rounded-2xl border border-teal/50 bg-teal/10 px-6 py-6 text-center"><p className="text-lg font-semibold text-white">Tunance</p><p className="text-sm text-slate-300">rules + calibrated score</p></div>
        <span aria-hidden className="hidden text-teal lg:block">→</span>
        <div className="flex flex-wrap gap-2 lg:flex-col"><Pill v="ALLOW" /><Pill v="REVIEW" /><Pill v="BLOCK" /></div>
        <div className="flex items-center gap-4"><span aria-hidden className="text-teal">→</span><div className={box}>Signed token</div><span aria-hidden className="text-teal">→</span><div className={box}>Payment gateway</div></div>
      </div>
    </div>
  );
}

function Feature({ i, title, body, bullets, tag }: { i: number; title: string; body: string; bullets: string[]; tag: string }) {
  return (
    <Reveal>
      <div className={`grid items-center gap-8 py-10 md:grid-cols-2 ${i % 2 ? "md:[&>*:first-child]:order-2" : ""}`}>
        <div>
          <h3 className="text-2xl font-semibold text-white">{title}</h3>
          <p className="mt-3 text-slate-300">{body}</p>
        </div>
        <div className="card p-6">
          <p className="eyebrow">{tag}</p>
          <ul className="mt-4 space-y-2 font-mono text-sm text-slate-300">
            {bullets.map((b) => <li key={b} className="flex gap-2"><span aria-hidden className="text-teal">✓</span>{b}</li>)}
          </ul>
        </div>
      </div>
    </Reveal>
  );
}

function How() {
  return (
    <section id="how" className="px-5 py-12 sm:py-14">
      <div className="mx-auto max-w-5xl">
        <Reveal><p className="eyebrow">How it works</p><h2 className="h2">Every operation passes through one checkpoint.</h2></Reveal>
        <Diagram />
        <div className="mt-8 divide-y divide-white/5">
          <Feature i={0} tag="Document checks" title="Reads the invoice the way a careful clerk would" body="Deterministic checks on the document and against the supplier master, with the exact field or quote as evidence."
            bullets={["RIB and IBAN key validation", "Matricule fiscal format", "RIB vs supplier master", "Hidden or tiny text in the PDF"]} />
          <Feature i={1} tag="Prompt-injection classifier" title="A learned classifier that speaks the way people write" body="A model we trained on synthetic attacks catches instructions aimed at the agent, in the languages finance teams actually use."
            bullets={["French and Arabic", "Tunisian Derja", "Arabizi (Latin-script Arabic)", "Indirect injection inside documents"]} />
          <Feature i={2} tag="Policy" title="Your process, enforced" body="Rules for who may do what: approvals required, roles checked, segregation of duties kept, unknown roles denied by default."
            bullets={["Approval required above limits", "Default-deny for unknown roles", "Segregation of duties", "External recipients held for review"]} />
          <Feature i={3} tag="Gateway" title="No token, no payment" body="Allowed operations get a signed token bound to the document hashes. The gateway verifies it and refuses everything else, including when Tunance is unreachable."
            bullets={["Signed decision token", "Bound to document hashes", "Fail-closed gateway", "REVIEW needs a human signature"]} />
        </div>
      </div>
    </section>
  );
}

function Evidence() {
  const u = m.unseen;
  const stats = [
    ["Recall on attacks", u.recall, `95% CI ${u.recallCi[0]} to ${u.recallCi[1]}; REVIEW or BLOCK`],
    ["Legit operations blocked", u.blockFpr, `of ${u.nLegit} legitimate cases`],
    ["Legit operations sent to review", u.legitFpr, `95% CI ${u.legitFprCi[0]} to ${u.legitFprCi[1]}; held for a human, not blocked`],
    ["Latency p50 / p95", `${u.p50} / ${u.p95} ms`, "offline, no LLM calls"],
  ];
  return (
    <section id="evidence" className="px-5 py-12 sm:py-14">
      <div className="mx-auto max-w-6xl">
        <Reveal>
          <p className="eyebrow">Evidence</p>
          <h2 className="h2">Measured on a blind test set, written without access to our code.</h2>
          <p className="mt-3 text-slate-300">{u.label}. Synthetic data. {u.n} cases ({u.nAttack} attacks, {u.nLegit} legitimate). Small set, wide intervals; we report the misses too.</p>
        </Reveal>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {stats.map(([l, v, s], i) => (
            <Reveal key={l} delay={i * 0.06}>
              <div className="card h-full p-6"><p className="text-sm text-slate-300">{l}</p><p className="mt-2 text-4xl font-semibold tabular-nums text-white">{v}</p><p className="mt-2 text-sm text-slate-300">{s}</p></div>
            </Reveal>
          ))}
        </div>
        {u.second && <p className="mt-4 text-sm text-slate-300">After fixes informed by run 1 (run 2): see report.</p>}
        <div className="mt-8 flex flex-wrap gap-4 text-sm">
          <a className="text-teal underline underline-offset-4 hover:text-white" href={`${DOCS}/EVAL_REPORT.md`}>Full evaluation report</a>
          <a className="text-teal underline underline-offset-4 hover:text-white" href={`${DOCS}/FAILURES.md`}>FAILURES.md: what we got wrong</a>
        </div>
      </div>
    </section>
  );
}

function Responsible() {
  const items = [
    ["Operations, never people", "Verdicts say an operation is flagged or suspicious. They never accuse anyone."],
    ["No legitimate operation hard-blocked", "In our tests (dev and blind set), uncertain legitimate cases went to REVIEW, never BLOCK."],
    ["Humans decide the grey zone", "REVIEW needs a human signature before the gateway pays."],
    ["A local-model path", "The deterministic core runs fully offline; the LLM only adds findings or explanations and can never lower a risk level."],
    ["Fairness, measured", "False-positive rates are reported per slice: language (FR, AR, Derja, Arabizi), supplier age and amount band. See the evaluation report."],
    ["Honest limits", "No OCR (scanned images are not read). Synthetic data only; not validated on real bank traffic."],
  ];
  return (
    <section id="responsible" className="px-5 py-12 sm:py-14">
      <div className="mx-auto max-w-5xl">
        <Reveal><p className="eyebrow">Responsible AI</p><h2 className="h2">Asymmetric trust: AI may raise a flag, never lower one.</h2></Reveal>
        <div className="mt-10 grid gap-4 md:grid-cols-2">
          {items.map(([t, d], i) => (
            <Reveal key={t} delay={i * 0.05}><div className="card h-full p-6"><h3 className="font-medium text-white">{t}</h3><p className="mt-2 text-sm text-slate-300">{d}</p></div></Reveal>
          ))}
        </div>
        <p className="mt-6 text-sm"><a className="text-teal underline underline-offset-4 hover:text-white" href={`${DOCS}/EVAL_REPORT.md`}>Per-slice results in the evaluation report</a></p>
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

function Closing() {
  return (
    <section className="px-5 py-12 sm:py-14">
      <Reveal className="mx-auto max-w-3xl text-center">
        <h2 className="h2">Let agents pay. Verify before they do.</h2>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <a href={GH} className="rounded-full bg-teal px-6 py-3 text-sm font-semibold text-navy-950 hover:bg-teal/90">View on GitHub</a>
          <a href={DEMO} className="rounded-full border border-white/20 px-6 py-3 text-sm font-semibold text-white hover:border-teal">Watch the demo</a>
        </div>
      </Reveal>
    </section>
  );
}

export default function Page() {
  return (
    <>
      <Nav />
      <main>
        <Hero />
        <Problem />
        <Attack />
        <How />
        <Evidence />
        <Responsible />
        <section id="faq" className="px-5 py-12 sm:py-14"><div className="mx-auto max-w-3xl"><Reveal><p className="eyebrow">FAQ</p><h2 className="h2 mb-8">Questions we expect.</h2></Reveal><Faq items={faq} /></div></section>
        <Closing />
      </main>
      <footer className="border-t border-white/5 px-5 py-10 text-sm text-slate-300">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <span>Built at TuniHack 12.0, ENSI. Synthetic data only.</span>
          <a className="hover:text-white" href={GH}>GitHub</a>
        </div>
      </footer>
    </>
  );
}
