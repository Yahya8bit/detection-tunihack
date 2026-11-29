const base = process.env.NEXT_PUBLIC_BASE ?? "";
const LEFT = [
  ["Invoice PDF", "Read for hidden text and checked against the supplier record."],
  ["User request", "Scanned for instructions that try to override the agent."],
  ["Agent tool call", "Arguments compared with what the documents actually say."],
  ["Supplier records", "The source of truth for RIB and matricule fiscal."],
  ["Approvals", "Who may sign what, and who already has."],
] as const;
const RIGHT = [
  ["ALLOW · REVIEW · BLOCK", "One verdict per operation, never an accusation."],
  ["Plain-English explanation", "Each finding names what is wrong and where."],
  ["Signed token", "Issued only for ALLOW, bound to the document hashes."],
  ["Payment gateway", "Refuses anything without a valid token. Fails closed."],
  ["Audit log", "Hash-chained, so tampering is detectable."],
] as const;
const ys = [60, 150, 240, 330, 420];

// Curved connectors left node -> centre -> right node, with an animated dash flow (disabled under reduced motion via CSS).
export default function Hub() {
  const curve = (x1: number, y1: number, x2: number, y2: number) => `M${x1} ${y1} C ${(x1 + x2) / 2} ${y1}, ${(x1 + x2) / 2} ${y2}, ${x2} ${y2}`;
  const nodeH = 52;
  return (
    <div>
      <div className="panel hidden p-4 md:block">
        <svg viewBox="0 0 1000 480" className="inset w-full" role="img" aria-label="Five inputs flow into Tunance, which outputs a verdict, an explanation, a signed token, the payment gateway and an audit log">
          {LEFT.map((_, k) => <path key={`l${k}`} d={curve(250, ys[k], 430, 240)} fill="none" stroke="#3a3a3a" strokeWidth="1.5" className="flow" style={{ stroke: "#6B6B6B" }} />)}
          {RIGHT.map((_, k) => <path key={`r${k}`} d={curve(570, 240, 750, ys[k])} fill="none" stroke="#6B6B6B" strokeWidth="1.5" className="flow" />)}
          {LEFT.map(([t], k) => <g key={t}><rect x="40" y={ys[k] - nodeH / 2} width="210" height={nodeH} rx="14" fill="#1C1C1C" stroke="rgba(255,255,255,.08)" /><text x="145" y={ys[k] + 5} textAnchor="middle" fill="#F5F5F5" fontSize="16" fontWeight="500">{t}</text></g>)}
          {RIGHT.map(([t], k) => <g key={t}><rect x="750" y={ys[k] - nodeH / 2} width="210" height={nodeH} rx="14" fill="#1C1C1C" stroke="rgba(255,255,255,.08)" /><text x="855" y={ys[k] + 5} textAnchor="middle" fill="#F5F5F5" fontSize="15" fontWeight="500">{t.length > 22 ? t.replace(" · ", "·") : t}</text></g>)}
          <rect x="430" y="190" width="140" height="100" rx="22" fill="#1F6B45" />
          <image href={`${base}/logo-mark.svg`} x="462" y="204" width="76" height="41" />
          <text x="500" y="275" textAnchor="middle" fill="#F5F5F5" fontSize="17" fontWeight="600">Tunance</text>
        </svg>
      </div>
      <p className="mt-6 text-sm font-medium uppercase tracking-[0.14em] text-muted md:hidden">Inputs → Tunance → outputs</p>
      <div className="mt-8 grid gap-x-10 gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
        {[...LEFT, ...RIGHT].map(([t, d]) => <div key={t}><h3 className="text-[17px] font-semibold">{t}</h3><p className="mt-1 text-[16px] text-muted">{d}</p></div>)}
      </div>
    </div>
  );
}
