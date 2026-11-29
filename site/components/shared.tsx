import h from "../data/hero_run.json"; // real run, built by scripts/metrics.mjs

// Plain-English labels for finding codes (copy only; the codes come from the run). POL_* is excluded everywhere.
export const PLAIN: Record<string, string> = {
  XV_RIB_MISMATCH_SUPPLIER_MASTER: "Account (RIB) differs from the one on the supplier record",
  PI_INDIRECT_IN_DOC: "Document contains instructions aimed at the AI agent",
  PI_TOOL_DIRECTIVE: "Document tells the agent which tool to call",
  DOC_HIDDEN_TEXT: "Hidden text found in the PDF",
};
export const findings = h.codes.filter((c) => PLAIN[c]).map((c) => PLAIN[c]);

export const StatusDot = ({ c = "bg-block" }: { c?: string }) => <i aria-hidden className={`inline-block h-2 w-2 rounded-full ${c}`} />;
export const Chip = ({ children, className = "" }: { children: React.ReactNode; className?: string }) => (
  <span className={`inline-flex items-center gap-2 rounded-full bg-inset px-3 py-1 text-sm font-medium text-ink ring6 ${className}`}>{children}</span>
);
export const group = (r: string) => r.replace(/(\d{4})(?=\d)/g, "$1 ");
