"""Tunance MCP server — exactly 3 tools. assess_security_risk is the only token issuer."""
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from tunance.contracts import AssessmentRequest, DocumentIn
from tunance.store.db import get_engine, get_session

from . import service

mcp = FastMCP("tunance")


def _session():
    return get_session(get_engine())


@mcp.tool()
def assess_security_risk(request: dict[str, Any]) -> dict[str, Any]:
    """Assess a proposed financial operation (AssessmentRequest JSON). Returns a Verdict with
    ALLOW/REVIEW/BLOCK, evidence and, if a transaction is given, a signed decision token."""
    try:
        v = service.assess_security_risk(_session(), AssessmentRequest.model_validate(request))
    except service.InvoiceNotFound as e:
        return {"error": "invoice_not_found", "invoice_ref": str(e), "decision": "BLOCK",
                "decision_token": None}
    return v.model_dump(mode="json")


@mcp.tool()
def inspect_document(doc_id: str) -> dict[str, Any]:
    """Run document-security checks on a stored document (never issues a token)."""
    s = _session()
    from tunance.store.models import Document
    d = s.get(Document, doc_id)
    if d is None:
        return {"error": "document_not_found"}
    req = AssessmentRequest(request_id=f"inspect-{doc_id}", documents=[service.to_input(d)])
    return service.run_module("document", s, req)


@mcp.tool()
def detect_prompt_injection(text: str) -> dict[str, Any]:
    """Scan text (a prompt or document text) for prompt-injection (never issues a token)."""
    req = AssessmentRequest(
        request_id="pi-scan",
        documents=[DocumentIn(doc_id="text", filename="text.txt", mime="text/plain", text=text)])
    return service.run_module("prompt_security", _session(), req)


def main(argv: list[str] | None = None) -> None:
    a = argv if argv is not None else sys.argv[1:]
    mcp.run(transport="streamable-http" if "--http" in a else "stdio")


if __name__ == "__main__":
    main()
