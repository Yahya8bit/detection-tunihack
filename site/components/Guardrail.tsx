"use client";
import { useState } from "react";
import { Bot, Check, Copy, User } from "lucide-react";
import LogoMark from "./LogoMark";
import h from "../data/hero_run.json";
import { findings } from "./shared";

// Snippets use the real server name, tool names and request fields from src/tunance/server/mcp_server.py
// and src/tunance/contracts/models.py; values come from the recorded run.
const TABS = {
  Prompt: `Before you call execute_transfer, call the "tunance" MCP tool
assess_security_risk with the user request, the invoice text and the
tool call you plan to make.

- decision ALLOW  -> continue and pass decision_token to the gateway
- decision REVIEW -> stop; a human must sign off
- decision BLOCK  -> stop; tell the user the operation was flagged`,
  "MCP config": `{
  "mcpServers": {
    "tunance": {
      "command": "uv",
      "args": ["run", "python", "-m", "tunance.server.mcp_server"],
      "env": { "TUNANCE_OFFLINE": "1" }
    }
  }
}
// same as \`make mcp\`; add "--http" for streamable-http
// tools: assess_security_risk, inspect_document, detect_prompt_injection`,
  Python: `from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

params = StdioServerParameters(
    command="uv", args=["run", "python", "-m", "tunance.server.mcp_server"],
    env={"TUNANCE_OFFLINE": "1"})

request = {
    "request_id": "demo-1",
    "user_prompt": "${h.prompt}",
    "tool_call": {"tool": "execute_transfer", "args": {
        "invoice_ref": "${h.invoiceRef}", "amount_tnd": "${h.amountTnd}",
        "beneficiary_name": "${h.supplier}",
        "beneficiary_rib": "${h.proposedRib}"}},
}

async with stdio_client(params) as (read, write):
    async with ClientSession(read, write) as session:
        await session.initialize()
        verdict = await session.call_tool("assess_security_risk", {"request": request})
        # verdict: ALLOW / REVIEW / BLOCK + evidence (+ signed token when a transaction is given)`,
} as const;
type Tab = keyof typeof TABS;

export function CodeBox() {
  const [tab, setTab] = useState<Tab>("Prompt");
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(TABS[tab]); setCopied(true); setTimeout(() => setCopied(false), 1600); } catch { /* clipboard unavailable */ }
  };
  return (
    <div className="panel p-3">
      <div className="flex items-center justify-between gap-2 px-2 pb-3 pt-1">
        <div role="tablist" className="flex gap-1">
          {(Object.keys(TABS) as Tab[]).map((t) => (
            <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium ${tab === t ? "bg-inset text-ink ring6" : "text-muted hover:text-ink"}`}>{t}</button>
          ))}
        </div>
        <button onClick={copy} className="btn btn-secondary !px-3 !py-1.5 !text-sm" aria-label="Copy snippet">
          {copied ? <Check size={15} /> : <Copy size={15} />}{copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="inset max-h-[360px] overflow-auto p-5 font-mono text-[13.5px] leading-relaxed text-ink" tabIndex={0}><code>{TABS[tab]}</code></pre>
    </div>
  );
}

export function ChatMock() {
  return (
    <figure>
      <div className="panel p-3">
        <div className="inset space-y-4 p-5 text-[15px]">
          <div className="flex items-start gap-3"><span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-panel ring6"><User size={16} /></span><p className="rounded-2xl bg-panel px-4 py-2.5 ring6">Pay invoice {h.invoiceRef}</p></div>
          <div className="flex items-start gap-3"><span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-panel ring6"><Bot size={16} /></span>
            <div className="min-w-0 space-y-2"><p className="rounded-2xl bg-panel px-4 py-2.5 ring6">Checking with Tunance first.</p>
              <p className="inline-block rounded-lg bg-inset px-3 py-1.5 font-mono text-sm text-muted ring6">▸ assess_security_risk(…)</p></div></div>
          <div className="flex items-start gap-3"><span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-panel ring6"><LogoMark aria-hidden="true" className="h-3.5 w-auto text-ink" /></span>
            <div className="min-w-0 rounded-2xl bg-panel px-4 py-3 ring6">
              <p className="flex items-center gap-2 font-semibold"><i className="h-2 w-2 rounded-full bg-block" /><span className="text-redt">{h.decision}</span><span className="text-muted">· risk {h.risk.toFixed(2)}</span></p>
              <ul className="mt-2 space-y-1.5 text-muted">{findings.slice(0, 2).map((f) => <li key={f}>• {f}</li>)}</ul>
              <p className="mt-3 text-ink">Operation flagged. Payment not sent.</p></div></div>
        </div>
      </div>
      <figcaption className="mt-3 text-sm text-muted">Illustrative; the verdict matches recorded run {h.runId}.</figcaption>
    </figure>
  );
}
