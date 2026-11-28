"""FastAPI POST /assess for the UI. Same service as the MCP tool."""
from fastapi import FastAPI, HTTPException

from tunance.contracts import AssessmentRequest, Verdict
from tunance.store.db import get_engine, get_session

from . import service

app = FastAPI(title="Tunance")


@app.post("/assess")
def assess(req: AssessmentRequest) -> Verdict:
    try:
        return service.assess_security_risk(get_session(get_engine()), req)
    except service.InvoiceNotFound as e:
        raise HTTPException(404, f"invoice_not_found: {e}") from e
