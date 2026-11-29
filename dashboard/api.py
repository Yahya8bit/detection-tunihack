"""Tunance dashboard API: review queue, history and manual payment entry on the Tunance engine.

Run from the repository root:  uvicorn dashboard.api:app --port 8100   (make dashboard)
"""
import hmac
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.base import BaseHTTPMiddleware

from dashboard import db, service
from tunance.contracts import AssessmentRequest
from tunance.server import manual

STATIC = Path(__file__).resolve().parent / "static"
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        return response


app = FastAPI(title="Tunance Dashboard", version="0.2.0")
app.add_middleware(SecurityHeaders)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def require_api_key(x_api_key: str | None):
    """If DASHBOARD_API_KEY is set, the agent endpoint needs a matching X-API-Key header."""
    expected = os.environ.get("DASHBOARD_API_KEY")
    if expected and not (x_api_key and hmac.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="Missing or invalid API key")


def field_errors(exc: manual.ManualError) -> JSONResponse:
    return JSONResponse({"detail": str(exc), "errors": exc.fields}, status_code=422)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "tunance_engine", "workers": 6, "demo": False}


@app.get("/api/stats")
def stats():
    return db.stats()


@app.get("/api/trends")
def trends(days: int = Query(14, ge=1, le=90)):
    """Per-day value (millimes) by engine decision, for the dashboard charts."""
    return db.trends(days)


# ------------------------------------------------------------------ manual entry
@app.get("/api/suppliers")
def suppliers():
    """Supplier names for the form's dropdown (never their master RIB)."""
    return service.suppliers(service.session())


@app.get("/api/users")
def users():
    return service.users(service.session())


@app.get("/api/validate/rib")
def validate_rib(rib: str = Query("", max_length=40)):
    """Live RIB check for the form, using the same validator as the detectors (tn/rib.py)."""
    return manual.rib_check(rib)


@app.post("/api/manual", status_code=201)
async def manual_entry(
    supplier_id: str = Form("", max_length=40),
    amount_tnd: str = Form("", max_length=20),
    beneficiary_rib: str = Form("", max_length=40),
    invoice_ref: str = Form("", max_length=60),
    initiator_id: str = Form("", max_length=40),
    file: UploadFile | None = File(None),  # noqa: B008
):
    """Manual path (channel "manual"): a finance user enters a payment by hand, with an optional invoice PDF."""
    pdf, name = None, None
    if file is not None and file.filename:
        pdf = await file.read(manual.MAX_PDF_BYTES + 1)
        name = file.filename
    try:
        return service.record_manual(
            {"supplier_id": supplier_id, "amount_tnd": amount_tnd, "beneficiary_rib": beneficiary_rib,
             "invoice_ref": invoice_ref, "initiator_id": initiator_id}, pdf, name)
    except manual.ManualError as exc:
        fields = dict(exc.fields)
        try:  # report every bad field at once, not only the first one
            manual.parse_entry({"supplier_id": supplier_id, "amount_tnd": amount_tnd, "beneficiary_rib": beneficiary_rib,
                                "invoice_ref": invoice_ref, "initiator_id": initiator_id})
        except manual.ManualError as again:
            fields = {**again.fields, **{k: v for k, v in fields.items() if k not in again.fields}}
        if pdf is not None:
            try:
                manual.check_pdf(pdf)
            except manual.ManualError as bad:
                fields.update(bad.fields)
        return field_errors(manual.ManualError(fields))


@app.post("/api/inspect", status_code=201)
def inspect_agent_request(req: AssessmentRequest, x_api_key: str | None = Header(default=None)):
    """Agent path (channel "agent"): the agent/gateway sends its AssessmentRequest and gets the stored inspection back."""
    require_api_key(x_api_key)
    try:
        return service.record_agent(req)
    except manual.ManualError as exc:
        return field_errors(exc)


# ------------------------------------------------------------------ queue, history, decisions
@app.get("/api/inspections")
def list_inspections(
    channel: Literal["agent", "manual"] | None = None,
    decision: Literal["ACCEPT", "REVIEW", "REJECT", "NO_VERDICT"] | None = None,
    view: Literal["pending", "history", "all"] = "all",
    limit: int = Query(100, ge=1, le=200),
):
    return db.list_records(source=channel, decision=decision, limit=limit,
                           pending_only=view == "pending", reviewed_only=view == "history")


@app.get("/api/inspections/{record_id}")
def get_inspection(record_id: str):
    record = db.get(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Inspection not found")
    return record


@app.get("/api/inspections/{record_id}/documents/{index}")
def get_document(record_id: str, index: int):
    record = db.get(record_id)
    found = service.resolve_document(record, index) if record else None
    if not found:
        raise HTTPException(status_code=404, detail="Document not available")
    path, media_type = found
    return FileResponse(path, media_type=media_type, headers={"Content-Disposition": "inline"})


@app.post("/api/inspections/{record_id}/execute")
def execute_inspection(record_id: str):
    """ALLOW only: send the transaction and its token to the real gateway. Everything else is refused by the gateway."""
    rec = db.get(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Inspection not found")
    if rec["decision"] != "ACCEPT":
        raise HTTPException(status_code=409, detail="Only an ALLOW decision can be sent to the gateway directly")
    return service.execute(record_id)


class DecisionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=80)
    note: str | None = Field(default=None, max_length=1000)


@app.post("/api/inspections/{record_id}/decision")
def decide(record_id: str, body: DecisionBody):
    """A human decision on a REVIEW item. Approve signs as the reviewer and sends it to the gateway; reject closes it."""
    rec = db.get(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Inspection not found")
    if rec["decision"] != "REVIEW":
        raise HTTPException(status_code=409, detail="Only operations in REVIEW can be decided here")
    status = "approved" if body.decision == "approve" else "rejected"
    if not db.set_review(record_id, status, body.reviewer.strip(), body.note):
        raise HTTPException(status_code=409, detail="Already decided")
    execution = service.execute(record_id, reviewer=body.reviewer.strip()) if status == "approved" else None
    return {**db.get(record_id), "execution": execution}
