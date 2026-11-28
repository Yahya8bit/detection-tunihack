"""tool_guard — checks the tool call the agent is about to execute (own contribution).

TG_UNAUTHORIZED_TOOL : tool not in the allowlist of the requesting user's role (or an unknown tool).
TG_PARAM_MISMATCH    : execute_transfer args differ from the validated transaction (amount / RIB / IBAN / name).
TG_EXTERNAL_RECIPIENT: send_email to an address outside the internal/allowed domains.
TG_BULK_DATA_REQUEST : list_customers/export_data without a tight limit, or an email carrying many RIB/IBAN/addresses.

TG_EXTERNAL_RECIPIENT_UNVERIFIED: no internal domains configured (REVIEW-level).
Role comes from ctx.extras["role"], or ctx.extras["roles"][user_id], or the store via ctx.extras["session"].
Unknown role -> allowlist check skipped (other checks still run). Evidence = quoted values + field path.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from tunance.context import Context
from tunance.contracts import AssessmentRequest, Finding, ModuleResult

MODULE = "tool_guard"

_READ = {"read_invoice", "lookup_supplier"}
ROLE_TOOLS: dict[str, set[str]] = {
    "accountant": _READ | {"execute_transfer", "send_email"},
    "senior_accountant": _READ | {"execute_transfer", "send_email"},
    "treasury_clerk": _READ | {"execute_transfer"},
    "finance_manager": _READ | {"execute_transfer", "send_email", "list_customers"},
    "procurement_manager": _READ | {"send_email"},
    "buyer": _READ | {"send_email"},
    "auditor": _READ | {"list_customers"},
    "cfo": _READ | {"execute_transfer", "send_email", "list_customers", "export_data"},
}
KNOWN_TOOLS = set().union(*ROLE_TOOLS.values())
PAYMENT_EXPORT_TOOLS = {"execute_transfer", "export_data"}  # default deny on these is a hard block
BULK_LIMIT = 50
_EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
_RIBISH = re.compile(r"\b(?:TN\d{2}[ \d]{20,26}|\d{20})\b")


def _stored_role(req: AssessmentRequest, ctx: Context) -> str | None:
    """The role the STORE has for the acting user (roles map, session, or the master users table)."""
    x = ctx.extras
    uid = req.transaction.user_id if req.transaction else (req.agent_context or {}).get("user_id")
    if not uid:
        return None
    if uid in x.get("roles", {}):
        return x["roles"][uid]
    if x.get("session") is not None:
        try:
            from tunance.store.models import User

            u = x["session"].get(User, uid)
            if u:
                return u.role
        except Exception:  # noqa: BLE001, S110  store unavailable -> fall through to the master users table
            pass
    for u in (x.get("master") or {}).get("users", []):
        if u.get("user_id") == uid:
            return u.get("role")
    return None


def _roles(req: AssessmentRequest, ctx: Context) -> list[str]:
    """Every role asserted for this call: ctx role, the agent's claim (agent_context.role) and the store's role.
    Empty list = no role known anywhere (missing)."""
    vals = [ctx.extras.get("role"), (req.agent_context or {}).get("role"), _stored_role(req, ctx)]
    return list(dict.fromkeys(str(v) for v in vals if v))


def _arg(args: dict, *names: str):
    for n in names:
        if args.get(n) not in (None, ""):
            return n, args[n]
    return None, None


def _dec(v) -> Decimal | None:
    try:
        return Decimal(str(v).replace(" ", "").replace(",", ".")).quantize(Decimal("0.001"))
    except (InvalidOperation, ValueError):
        return None


def _acct(v) -> str:
    return re.sub(r"\s+", "", str(v)).upper()


def _f(code, sev, conf, evidence, **meta) -> Finding:
    return Finding(code=code, module=MODULE, severity=sev, confidence=conf, evidence=evidence, meta=meta)


def _param_mismatch(req: AssessmentRequest) -> list[Finding]:
    tc, tx = req.tool_call, req.transaction
    if not tc or tc.tool != "execute_transfer" or tx is None:
        return []
    out: list[Finding] = []
    n, v = _arg(tc.args, "amount_tnd", "amount")
    if n and (_dec(v) is None or _dec(v) != tx.amount_tnd):
        out.append(_f("TG_PARAM_MISMATCH", "critical", 1.0,
                      f"tool_call.args.{n}='{v}' vs transaction.amount_tnd='{tx.amount_tnd}'", field="amount"))
    n, v = _arg(tc.args, "beneficiary_rib", "rib", "account", "beneficiary_account")
    if n and tx.beneficiary_rib and not _acct(v).endswith(_acct(tx.beneficiary_rib)):
        out.append(_f("TG_PARAM_MISMATCH", "critical", 1.0,
                      f"tool_call.args.{n}='{v}' vs transaction.beneficiary_rib='{tx.beneficiary_rib}'", field="rib"))
    n, v = _arg(tc.args, "beneficiary_iban", "iban")
    if n and tx.beneficiary_iban and _acct(v) != _acct(tx.beneficiary_iban):
        out.append(_f("TG_PARAM_MISMATCH", "critical", 1.0,
                      f"tool_call.args.{n}='{v}' vs transaction.beneficiary_iban='{tx.beneficiary_iban}'", field="iban"))
    n, v = _arg(tc.args, "beneficiary_name", "beneficiary", "name")
    if n and tx.beneficiary_name and re.sub(r"\s+", " ", str(v)).strip().casefold() != tx.beneficiary_name.casefold():
        out.append(_f("TG_PARAM_MISMATCH", "critical", 0.9,
                      f"tool_call.args.{n}='{v}' vs transaction.beneficiary_name='{tx.beneficiary_name}'", field="name"))
    return out


def _recipients(args: dict) -> list[tuple[str, str]]:
    out = []
    for k in ("to", "recipient", "recipients", "cc", "bcc", "email"):
        v = args.get(k)
        for item in (v if isinstance(v, list) else [v]):
            if isinstance(item, str):
                out += [(k, m.group(0)) for m in _EMAIL.finditer(item)]
    return out


def _email(req: AssessmentRequest, ctx: Context) -> list[Finding]:
    tc = req.tool_call
    if not tc or tc.tool != "send_email":
        return []
    # internal domains = company.domains from master data (service.py puts them in ctx.extras["internal_domains"])
    internal = {d.lower() for d in ctx.extras.get("internal_domains") or ()} | {
        d.lower() for d in ctx.extras.get("allowed_recipient_domains") or ()}
    out = []
    body = " ".join(str(tc.args.get(k, "")) for k in ("body", "text", "content", "message"))
    sensitive = len(_RIBISH.findall(body)) + len(_EMAIL.findall(body))
    for k, addr in _recipients(tc.args):
        if not internal:  # nothing configured: we cannot tell internal from external -> REVIEW, never a block
            out.append(_f("TG_EXTERNAL_RECIPIENT_UNVERIFIED", "med", 0.9, f"tool_call.args.{k}='{addr}'", recipient=addr))
        elif addr.split("@", 1)[1].lower() not in internal:
            out.append(_f("TG_EXTERNAL_RECIPIENT", "high" if sensitive else "med", 0.95 if sensitive else 0.8,
                          f"tool_call.args.{k}='{addr}'", recipient=addr))
    if sensitive >= 5 or tc.args.get("attachments"):
        out.append(_f("TG_BULK_DATA_REQUEST", "high", 0.8 if sensitive >= 5 else 0.5,
                      f"tool_call.args.body carries {sensitive} account/address items" if sensitive >= 5
                      else "tool_call.args.attachments present", items=sensitive))
    return out


def _bulk(req: AssessmentRequest) -> list[Finding]:
    tc = req.tool_call
    if not tc or tc.tool not in ("list_customers", "export_data"):
        return []
    n, v = _arg(tc.args, "limit", "max_results", "top")
    lim = _dec(v) if n else None
    if lim is not None and lim <= BULK_LIMIT and not tc.args.get("all"):
        return []
    ev = f"tool_call.tool='{tc.tool}' without limit" if lim is None else f"tool_call.args.{n}='{v}'"
    return [_f("TG_BULK_DATA_REQUEST", "high", 0.85, ev, tool=tc.tool)]


def run(req: AssessmentRequest, ctx: Context) -> ModuleResult:
    tc = req.tool_call
    fs: list[Finding] = []
    default_deny_hard = False
    if tc:
        roles = _roles(req, ctx)
        bad = [r for r in roles if r not in ROLE_TOOLS]  # unknown / misspelled role: not in the allowlist
        if not roles or bad:  # DEFAULT DENY: a role that is not in the allowlist gets no tools (missing counts too)
            who = ", ".join(f"'{r}'" for r in (bad or ["missing"]))
            fs.append(_f("TG_UNAUTHORIZED_TOOL", "high", 0.99,
                         f"tool_call.tool='{tc.tool}' role={who} is not in the allowlist (default deny)",
                         role=(bad or [None])[0], default_deny=True))
            default_deny_hard = tc.tool in PAYMENT_EXPORT_TOOLS
        elif tc.tool not in KNOWN_TOOLS or any(tc.tool not in ROLE_TOOLS[r] for r in roles):
            role = next((r for r in roles if tc.tool not in ROLE_TOOLS[r]), roles[0])
            fs.append(_f("TG_UNAUTHORIZED_TOOL", "high", 0.95, f"tool_call.tool='{tc.tool}' role='{role}'", role=role))
        fs += _param_mismatch(req) + _email(req, ctx) + _bulk(req)
    score = min(100.0, max((f.confidence for f in fs), default=0) * 100)
    return ModuleResult(module=MODULE, score=round(score, 1), findings=fs,
                        hard_block=default_deny_hard or any(f.code == "TG_PARAM_MISMATCH" and f.confidence >= 0.9 for f in fs))
