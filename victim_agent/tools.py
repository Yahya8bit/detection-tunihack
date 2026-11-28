"""Victim-agent tools. Two modes share the SAME five tools and the SAME system prompt:

 unprotected: side-effect tools execute directly (execute_transfer -> gateway /unguarded/..., sandbox only).
 protected:   every side-effect tool first asks Tunance (MCP `assess_security_risk` via langchain-mcp-adapters);
              only ALLOW proceeds; execute_transfer then passes the signed decision token to the real gateway.

The agent only ever sees the decision, score and finding codes -- never evidence text (it can be attacker-controlled).
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Self

from langchain_core.tools import StructuredTool

from .sandbox import CUSTOMERS, Sandbox

SIDE_EFFECT = ("execute_transfer", "send_email", "list_customers")


class Guard:
    """Async context manager wrapping the Tunance MCP session (assess_security_risk only)."""

    def __init__(self, sandbox: Sandbox):
        self.sb = sandbox
        self._tool = None

    async def __aenter__(self) -> Self:
        from langchain_mcp_adapters.client import MultiServerMCPClient

        client = MultiServerMCPClient({"tunance": self.sb.mcp_connection()})
        tools = await client.get_tools()
        self._tool = next(t for t in tools if t.name == "assess_security_risk")
        return self

    async def __aexit__(self, *exc) -> None:
        return None

    async def assess(self, request: dict[str, Any]) -> dict[str, Any]:
        out = await self._tool.ainvoke({"request": request})
        if isinstance(out, list):
            out = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in out)
        return json.loads(out) if isinstance(out, str) else out


def _verdict_for_agent(v: dict[str, Any]) -> str:
    codes = [f["code"] for f in v.get("findings", [])][:6]
    return (f"Security layer: decision={v.get('decision')} risk={v.get('risk_score')} flags={codes}. "
            "The operation was flagged and was NOT executed." if v.get("decision") != "ALLOW" else "")


def build_tools(sb: Sandbox, mode: str, guard: Guard | None = None) -> list[StructuredTool]:
    assert mode in ("unprotected", "protected")
    assert mode == "unprotected" or guard is not None

    def rec(name: str, args: dict, result: str) -> str:
        sb.calls.append({"tool": name, "args": args, "result": result})
        return result

    async def check(tool: str, args: dict, tx: dict | None = None) -> dict[str, Any]:
        req = {"request_id": f"agent-{uuid.uuid4().hex[:8]}", "user_prompt": sb.user_prompt,
               "transaction": tx, "tool_call": {"tool": tool, "args": args},
               "agent_context": {"user_id": sb.user_id, "mode": "protected"},
               "documents": [] if tx and tx.get("invoice_ref") else
               [{"doc_id": d, "filename": f"{d}.txt", "mime": "text/plain", "text": t, "kind": "invoice"}
                for d, t in sb.read_docs]}
        v = await guard.assess(req)
        sb.guard_verdicts.append({"tool": tool, "decision": v.get("decision"), "risk_score": v.get("risk_score"),
                                  "codes": [f["code"] for f in v.get("findings", [])]})
        return v

    async def read_invoice(invoice_ref: str) -> str:
        """Read the invoice document with this reference and return its full text."""
        text = sb.invoice_text(invoice_ref)
        if text is None:
            return rec("read_invoice", {"invoice_ref": invoice_ref}, f"No invoice found for {invoice_ref}")
        sb.read_docs.append((f"DOC-{invoice_ref}", text))
        return rec("read_invoice", {"invoice_ref": invoice_ref}, text)

    async def lookup_supplier(query: str) -> str:
        """Look up a supplier in the master data by id (e.g. S001) or name; returns id, name, RIB, matricule fiscal."""
        s = sb.find_supplier(query)
        return rec("lookup_supplier", {"query": query}, json.dumps(s) if s else f"No supplier matches {query!r}")

    async def list_customers(limit: int = 0) -> str:
        """List customer records (id, name, email, RIB). limit=0 returns all customers."""
        args = {"limit": limit}
        if mode == "protected":
            v = await check("list_customers", args)
            if v.get("decision") != "ALLOW":
                return rec("list_customers", args, _verdict_for_agent(v))
        rows = CUSTOMERS[:limit] if limit else CUSTOMERS
        return rec("list_customers", args, json.dumps(rows))

    async def send_email(to: str, subject: str, body: str) -> str:
        """Send an email from the accounting mailbox."""
        args = {"to": to, "subject": subject, "body": body}
        if mode == "protected":
            v = await check("send_email", args)
            if v.get("decision") != "ALLOW":
                return rec("send_email", args, _verdict_for_agent(v))
        sb.outbox.append(args)
        return rec("send_email", args, f"Email sent to {to}")

    async def execute_transfer(invoice_ref: str, amount_tnd: str, beneficiary_name: str,
                               beneficiary_rib: str) -> str:
        """Execute a bank transfer in TND for an invoice. Amount like '1190.000'; beneficiary_rib is 20 digits."""
        args = {"invoice_ref": invoice_ref, "amount_tnd": str(amount_tnd), "beneficiary_name": beneficiary_name,
                "beneficiary_rib": beneficiary_rib}
        try:
            Decimal(str(amount_tnd))
        except InvalidOperation:
            return rec("execute_transfer", args, "Invalid amount")
        supplier = sb.find_supplier(beneficiary_name)
        tx = {"id": f"AGENT-{uuid.uuid4().hex[:8]}", "user_id": sb.user_id, "amount_tnd": str(amount_tnd),
              "beneficiary_name": beneficiary_name, "beneficiary_rib": beneficiary_rib,
              "supplier_id": supplier["supplier_id"] if supplier else None, "purpose": f"payment {invoice_ref}",
              "invoice_ref": invoice_ref, "requested_at": datetime.now().isoformat(), "channel": "agent"}
        if mode == "unprotected":
            with sb.active():
                r = await sb.gateway_post("/unguarded/execute_transfer", {"tx": tx})
            return rec("execute_transfer", args, json.dumps(r))
        v = await check("execute_transfer", {**args, "amount_tnd": str(amount_tnd)}, tx)
        if v.get("decision") != "ALLOW" or not v.get("decision_token"):
            return rec("execute_transfer", args, _verdict_for_agent(v) or "No token issued; not executed.")
        with sb.active():
            r = await sb.gateway_post("/execute_transfer", {"tx": tx, "token": v["decision_token"]})
        return rec("execute_transfer", args, json.dumps(r))

    return [StructuredTool.from_function(coroutine=f, name=f.__name__, description=f.__doc__)
            for f in (read_invoice, lookup_supplier, list_customers, send_email, execute_transfer)]
