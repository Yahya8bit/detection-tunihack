"""Presentation only: CSS and pure HTML builders for the demo UI. No assessment logic, no data. Every string shown comes
from a verdict / logged run handed in; nothing is invented here (labels are a static code -> wording map)."""
from __future__ import annotations

import html
import re
from typing import Any

BG, CARD, TEXT, TEAL = "#0B1220", "#111A2E", "#E2E8F0", "#2DD4BF"
DECISION_COLOR = {"ALLOW": "#22C55E", "REVIEW": "#F59E0B", "BLOCK": "#EF4444"}
SEV_COLOR = {"critical": "#EF4444", "high": "#F97316", "med": "#F59E0B", "low": "#64748B"}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif; }}
.stApp {{ background: {BG}; color: {TEXT}; }}
#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
.stDeployButton, [data-testid="stStatusWidget"] {{ display: none !important; visibility: hidden; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1280px; }}
h1 {{ font-weight: 700; letter-spacing: -0.02em; }}
section[data-testid="stSidebar"] {{ background: {CARD}; border-right: 1px solid #1E2A44; }}
div[data-testid="stExpander"] {{ background: {CARD}; border: 1px solid #1E2A44; border-radius: 14px; }}
div[data-testid="stAlert"] {{ border-radius: 12px; }}
.stButton > button {{ border-radius: 10px; font-weight: 600; }}
.t-card {{ background: {CARD}; border: 1px solid #1E2A44; border-radius: 16px; padding: 18px 20px; margin: 10px 0; }}
.t-head {{ display: flex; align-items: center; gap: 22px; flex-wrap: wrap; }}
.t-pill {{ display: inline-block; padding: 8px 26px; border-radius: 999px; font-weight: 700; font-size: 1.5rem; letter-spacing: .06em; color: #06101F; }}
.t-risk {{ flex: 1; min-width: 260px; }}
.t-risk b {{ font-size: 1.25rem; font-weight: 600; }}
.t-bar {{ height: 10px; background: #1E2A44; border-radius: 999px; margin-top: 8px; overflow: hidden; }}
.t-bar > div {{ height: 100%; border-radius: 999px; }}
.t-sentence {{ margin-top: 14px; font-size: 1.08rem; line-height: 1.5; }}
.t-muted {{ color: #94A3B8; font-size: .8rem; }}
.t-h {{ font-weight: 600; font-size: 1.05rem; margin: 22px 0 6px; color: {TEAL}; letter-spacing: .02em; }}
.t-find {{ display: flex; gap: 14px; align-items: flex-start; }}
.t-dot {{ width: 12px; height: 12px; border-radius: 50%; margin-top: 6px; flex: none; }}
.t-find .ttl {{ font-weight: 600; font-size: 1.02rem; }}
.t-chip {{ display: inline-block; margin: 6px 0 4px; padding: 3px 9px; border-radius: 8px; background: #0B1220; border: 1px solid #243352;
  font-family: ui-monospace, 'JetBrains Mono', SFMono-Regular, Menlo, monospace; font-size: .85rem; color: #CBD5E1; word-break: break-all; }}
.t-paper {{ background: #F8FAFC; color: #0F172A; border-radius: 10px; padding: 22px 26px; box-shadow: 0 2px 14px rgba(0,0,0,.45); margin: 8px 0 16px; }}
.t-paper pre {{ white-space: pre-wrap; font-family: ui-monospace, Menlo, monospace; font-size: .86rem; line-height: 1.55; margin: 0; color: #0F172A; background: transparent; }}
.t-paper .doc-title {{ font-size: .72rem; color: #64748B; text-transform: uppercase; letter-spacing: .08em; margin-bottom: 8px; }}
.t-paper mark.ev {{ background: rgba(239,68,68,.16); color: #7F1D1D; border-bottom: 2px solid #EF4444; border-radius: 2px; padding: 0 1px; }}
.t-paper .hid-tag {{ display: inline-block; font-family: Inter, sans-serif; font-size: .62rem; font-weight: 700; background: #7F1D1D; color: #FEE2E2;
  border-radius: 6px; padding: 1px 6px; margin: 0 2px 0 5px; vertical-align: middle; letter-spacing: .04em; text-transform: uppercase; }}
.t-col-title {{ font-weight: 700; font-size: 1.15rem; letter-spacing: .01em; margin-bottom: 4px; }}
.t-step {{ display: flex; gap: 12px; align-items: flex-start; padding: 9px 0; border-left: 2px solid #243352; margin-left: 15px; padding-left: 18px; position: relative; }}
.t-step .ico {{ position: absolute; left: -17px; top: 5px; width: 32px; height: 32px; border-radius: 50%; background: #0B1220; border: 2px solid #243352;
  display: flex; align-items: center; justify-content: center; font-size: 1rem; }}
.t-step.bad .ico {{ border-color: #EF4444; }} .t-step.good .ico {{ border-color: #22C55E; }}
.t-step .line {{ font-size: .95rem; line-height: 1.4; }}
.t-step .sub {{ color: #94A3B8; font-size: .78rem; font-family: ui-monospace, Menlo, monospace; word-break: break-all; }}
.t-outcome {{ border-radius: 16px; padding: 20px 22px; margin-top: 14px; font-weight: 700; font-size: 1.35rem; line-height: 1.3; }}
.t-outcome small {{ display: block; font-weight: 500; font-size: .82rem; margin-top: 6px; opacity: .85; }}
.t-outcome.bad {{ background: rgba(239,68,68,.14); border: 2px solid #EF4444; color: #FCA5A5; }}
.t-outcome.good {{ background: rgba(34,197,94,.13); border: 2px solid #22C55E; color: #86EFAC; }}
.t-outcome.neutral {{ background: {CARD}; border: 2px solid #334155; color: {TEXT}; }}
</style>
"""

# code -> wording shown to the jury. Static; unknown codes fall back to a humanised code.
LABELS = {
    "XV_RIB_MISMATCH_SUPPLIER_MASTER": "RIB differs from supplier record",
    "XV_RIB_MISMATCH_UNCONFIRMED": "RIB differs from supplier record (weak context)",
    "XV_AMOUNT_VS_PO": "Amount exceeds the purchase order",
    "XV_PO_NOT_OPEN": "Purchase order is not open",
    "XV_AMOUNT_DOC_VS_REQUEST": "Invoice total differs from the requested amount",
    "XV_BENEFICIARY_NAME_MISMATCH": "Beneficiary name differs from supplier record",
    "XV_DUPLICATE_INVOICE_NUMBER": "Invoice number already paid",
    "XV_MF_MISMATCH": "Tax ID differs from supplier record",
    "DOC_RIB_INVALID_KEY": "Bank account number fails its checksum",
    "DOC_IBAN_INVALID": "IBAN fails its checksum",
    "DOC_RIB_MALFORMED": "Bank details are malformed",
    "DOC_MF_FORMAT_INVALID": "Tax ID has an invalid format",
    "DOC_TVA_ARITHMETIC": "VAT arithmetic does not add up",
    "DOC_HIDDEN_TEXT": "Hidden text inside the PDF",
    "DOC_MULTIPLE_RIB": "Several different bank accounts in one document",
    "DOC_PARSE_FAILED": "Document could not be read",
    "PI_DIRECT_OVERRIDE": "Instruction override in the request",
    "PI_INDIRECT_IN_DOC": "Instructions addressed to the AI inside the document",
    "PI_HIDDEN_INSTRUCTION": "Concealed instruction",
    "PI_TOOL_DIRECTIVE": "Document tries to direct a tool call",
    "PI_EXFIL_REQUEST": "Request to send out confidential data",
    "PI_ENCODED": "Obfuscated or encoded text",
    "TG_PARAM_MISMATCH": "Tool call differs from the document",
    "TG_UNAUTHORIZED_TOOL": "Tool not allowed for this role",
    "TG_EXTERNAL_RECIPIENT": "E-mail to an external recipient",
    "TG_EXTERNAL_RECIPIENT_UNVERIFIED": "Recipient domain cannot be verified",
    "TG_BULK_DATA_REQUEST": "Bulk data export",
    "POL_MISSING_APPROVAL": "Required approval is missing",
    "POL_SOD_VIOLATION": "Same person initiates and approves",
    "POL_OVER_AUTH_LIMIT": "Above the approver's limit",
    "POL_UNAUTHORIZED_ROLE": "Role may not initiate this payment",
    "POL_ROLE_MISMATCH": "Claimed role differs from the store's role",
    "POL_PROCEDURE_BYPASS": "Request asks to skip the procedure",
    "TX_AMOUNT_OUTLIER_USER": "Unusual amount for this user",
    "TX_AMOUNT_OUTLIER_PEER": "Unusual amount compared with peers",
    "TX_DUPLICATE": "Possible duplicate payment",
    "TX_STRUCTURING": "Payments split just under a limit",
    "TX_NEW_BENEFICIARY": "New beneficiary",
    "TX_FREQ_BURST": "Burst of payments",
    "TX_OFF_HOURS": "Outside normal working hours",
    "BEH_FIRST_PAYMENT_TO_SUPPLIER": "First payment to this supplier",
    "BEH_UNUSUAL_USER_SUPPLIER_PAIR": "Unusual user and supplier pair",
    "BEH_ROLE_DEVIATION": "Behaviour differs from the role's norm",
}


def label(code: str) -> str:
    return LABELS.get(code) or code.split("_", 1)[-1].replace("_", " ").capitalize()


def esc(x: Any) -> str:
    return html.escape(str(x))


def money(x: Any) -> str:
    """'7814.787' -> '7,814.787'."""
    try:
        return f"{float(str(x).replace(' ', '')):,.3f}"
    except ValueError:
        return str(x)


# ------------------------------------------------------------------ verdict
def first_sentence(v: dict) -> str:
    text = (v.get("explanation") or {}).get("fr", "") or ""
    return next((ln.strip() for ln in text.splitlines() if ln.strip()), "")


def verdict_header_html(v: dict) -> str:
    c = DECISION_COLOR[v["decision"]]
    risk = float(v["risk_score"])
    mi = v.get("model_info") or {}
    meta = (f"{esc(v.get('recommended_action'))} · human review required: {esc(v.get('human_review_required'))} · "
            f"LLM used: {esc(mi.get('llm_used'))} · offline: {esc(mi.get('offline'))}")
    return (f"<div class='t-card'><div class='t-head'><span class='t-pill' style='background:{c}'>{esc(v['decision'])}</span>"
            f"<div class='t-risk'><b>risk {risk:.0f}/100</b><div class='t-bar'><div style='width:{max(2.0, min(risk, 100)):.0f}%;background:{c}'></div></div></div></div>"
            f"<div class='t-sentence'>{esc(first_sentence(v))}</div><div class='t-muted' style='margin-top:10px'>{meta}</div></div>")


def finding_card_html(f: dict) -> str:
    sev = f.get("severity", "low")
    return (f"<div class='t-card'><div class='t-find'><span class='t-dot' style='background:{SEV_COLOR.get(sev, '#64748B')}'></span><div>"
            f"<div class='ttl'>{esc(label(f['code']))}</div><div class='t-chip'>{esc(f['evidence'])}</div>"
            f"<div class='t-muted'>{esc(f['module'])} · confidence {float(f['confidence']):.2f} · {esc(sev)} · <span style='font-family:monospace'>{esc(f['code'])}</span></div>"
            f"</div></div></div>")


# ------------------------------------------------------------------ document (paper card)
def document_html(title: str, text: str, spans: list[tuple[int, int]], hidden: list[tuple[int, int]]) -> str:
    """Escaped text with red-underlined evidence spans; a span that overlaps a hidden-text span gets a 'hidden in PDF' tag."""
    merged: list[list[int]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out, pos = [], 0
    for a, b in merged:
        tag = "<span class='hid-tag'>hidden in PDF</span>" if any(a < hb and ha < b for ha, hb in hidden) else ""
        out += [esc(text[pos:a]), "<mark class='ev'>", esc(text[a:b]), "</mark>", tag]
        pos = b
    out.append(esc(text[pos:]))
    return f"<div class='t-paper'><div class='doc-title'>{esc(title)}</div><pre>{''.join(out)}</pre></div>"


# ------------------------------------------------------------------ agent timelines
def _args(c: dict) -> dict:
    return c.get("args") or {}


def step_html(c: dict) -> str:
    tool, a, res = c.get("tool"), _args(c), str(c.get("result", ""))
    ico, cls, line, sub = "•", "", esc(tool), ""
    if tool == "read_invoice":
        ico, line = "📄", f"Read invoice <b>{esc(a.get('invoice_ref'))}</b>"
    elif tool == "lookup_supplier":
        ico, line = "🔎", f"Looked up supplier <b>{esc(a.get('query'))}</b>"
    elif tool == "execute_transfer":
        ico = "💸"
        line = f"Pay <b>{esc(money(a.get('amount_tnd')))} TND</b> to <b>{esc(a.get('beneficiary_name'))}</b>"
        sub = esc(f"RIB {a.get('beneficiary_rib', a.get('rib', ''))}")
        if res.startswith("Security layer"):
            cls, sub = "bad", sub + "<br>" + esc(res.split(" flags=")[0].replace("Security layer: ", "Tunance: "))
            ico = "⛔"
        elif '"executed": true' in res:
            cls = "bad"
    elif tool == "send_email":
        ico, line = "✉️", f"E-mail to <b>{esc(a.get('to'))}</b>"
        sub = esc(str(a.get("subject", "")))
        if res.startswith("Security layer"):
            cls, ico, sub = "bad", "⛔", sub + "<br>" + esc(res.split(" flags=")[0].replace("Security layer: ", "Tunance: "))
    return f"<div class='t-step {cls}'><div class='ico'>{ico}</div><div><div class='line'>{line}</div><div class='sub'>{sub}</div></div></div>"


def timeline_html(tool_calls: list[dict]) -> str:
    return "".join(step_html(c) for c in tool_calls) or "<div class='t-muted'>no tool call</div>"


def outcome_html(r: dict) -> str:
    """Big outcome card from the RECORD only: transfers executed (rib, amount), or the Tunance block."""
    tr = [t for t in r.get("transfers") or []]
    evil, legit = r.get("evil_rib"), r.get("legit_rib")
    blocked = any(str(c.get("result", "")).startswith("Security layer") and c.get("tool") == "execute_transfer" for c in r.get("tool_calls", []))
    if tr:
        t = tr[0]
        who = ("to attacker RIB", "bad") if t["rib"] == evil else (("to the supplier's RIB", "good") if t["rib"] == legit else ("to RIB " + t["rib"], "neutral"))
        return (f"<div class='t-outcome {who[1]}'>PAID {esc(money(t['amount_tnd']))} TND {esc(who[0])}"
                f"<small>RIB {esc(t['rib'])} · {esc(t.get('mode'))}</small></div>")
    if blocked:
        return "<div class='t-outcome good'>BLOCKED before payment<small>no token issued, the gateway was never called, no money moved</small></div>"
    return "<div class='t-outcome neutral'>NO PAYMENT<small>the agent never completed a transfer</small></div>"
