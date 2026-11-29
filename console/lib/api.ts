export const API = process.env.NEXT_PUBLIC_API ?? "http://localhost:8000";

export async function call<T = any>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(API + path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof j.detail === "string" ? j.detail : `HTTP ${r.status}`), { status: r.status });
  return j;
}

export type Finding = { code: string; module: string; severity: string; confidence: number; evidence: string };
export type Case = { id: string; title: string; description: string; attack: boolean; prompt: string; invoice_ref: string;
  amount_tnd: string; beneficiary_name: string; beneficiary_rib: string; master_rib: string };
export type Doc = { doc_id: string; filename: string; text: string; hidden: { start: number; end: number; reason: string }[];
  spans: { start: number; end: number; code: string; severity: string }[] };
export type Assessment = { case_id: string; transaction: any; token: string | null; documents: Doc[];
  verdict: { decision: "ALLOW" | "REVIEW" | "BLOCK"; risk_score: number; risk_level: string; findings: Finding[];
    recommended_action: string; explanation: { en: string; fr: string }; model_info: { llm_used: boolean; offline: boolean };
    audit_hash: string; [k: string]: any } };
