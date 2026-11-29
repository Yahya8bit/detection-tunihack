import LogoMark from "./LogoMark";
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
const CX = 410, CW = 180, CY = 165, CH = 150; // centre node box
const edge = (k: number) => CY + 22 + k * ((CH - 44) / 4); // where each line meets the centre node's side

// Curved connectors run from each outer node's edge to a distinct point on the centre node's edge, ending in one small dot at each end.
export default function Hub() {
  const curve = (x1: number, y1: number, x2: number, y2: number) => `M${x1} ${y1} C ${(x1 + x2) / 2} ${y1}, ${(x1 + x2) / 2} ${y2}, ${x2} ${y2}`;
  const nodeH = 52;
  const dot = (x: number, y: number, key: string) => <circle key={key} cx={x} cy={y} r="3.5" className="fill-muted" />;
  return (
    <div>
      <div className="panel hidden p-4 md:block">
        <svg viewBox="0 0 1000 480" className="inset w-full" role="img" aria-label="Five inputs flow into Tunance, which outputs a verdict, an explanation, a signed token, the payment gateway and an audit log">
          {LEFT.map((_, k) => <g key={`l${k}`}><path d={curve(250, ys[k], CX, edge(k))} fill="none" strokeWidth="1.5" className="flow stroke-muted" />{dot(250, ys[k], "a")}{dot(CX, edge(k), "b")}</g>)}
          {RIGHT.map((_, k) => <g key={`r${k}`}><path d={curve(CX + CW, edge(k), 750, ys[k])} fill="none" strokeWidth="1.5" className="flow stroke-muted" />{dot(CX + CW, edge(k), "a")}{dot(750, ys[k], "b")}</g>)}
          {LEFT.map(([t], k) => <g key={t}><rect x="40" y={ys[k] - nodeH / 2} width="210" height={nodeH} rx="14" className="fill-panel" style={{ stroke: "var(--ring)" }} /><text x="145" y={ys[k] + 5} textAnchor="middle" className="fill-ink" fontSize="16" fontWeight="500">{t}</text></g>)}
          {RIGHT.map(([t], k) => <g key={t}><rect x="750" y={ys[k] - nodeH / 2} width="210" height={nodeH} rx="14" className="fill-panel" style={{ stroke: "var(--ring)" }} /><text x="855" y={ys[k] + 5} textAnchor="middle" className="fill-ink" fontSize="15" fontWeight="500">{t.length > 22 ? t.replace(" · ", "·") : t}</text></g>)}
          {/* centre node: neutral card with a green focal ring and a faint glow */}
          <rect x={CX - 7} y={CY - 7} width={CW + 14} height={CH + 14} rx="31" fill="#1F6B45" fillOpacity="0.08" />
          <g style={{ filter: "var(--node-shadow)" }}><rect x={CX} y={CY} width={CW} height={CH} rx="24" className="fill-panel" stroke="#1F6B45" strokeWidth="2" /></g>
          <LogoMark x={CX + CW / 2 - 36.5} y={CY + 30} width="73" height="40" className="text-ink" />
          <text x={CX + CW / 2} y={CY + 112} textAnchor="middle" className="fill-ink" fontSize="20" fontWeight="600" fontFamily="'Inter Variable', Inter, sans-serif">Tunance</text>
        </svg>
      </div>
      <p className="mt-6 text-sm font-medium uppercase tracking-[0.14em] text-muted md:hidden">Inputs → Tunance → outputs</p>
      <div className="mt-8 grid gap-x-10 gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
        {[...LEFT, ...RIGHT].map(([t, d]) => <div key={t}><h3 className="text-[17px] font-semibold">{t}</h3><p className="mt-1 text-[16px] text-muted">{d}</p></div>)}
      </div>
    </div>
  );
}
