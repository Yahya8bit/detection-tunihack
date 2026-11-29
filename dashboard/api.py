"""Tunance dashboard API.

Run from the repository root:  uvicorn dashboard.api:app --port 8000
"""
import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.base import BaseHTTPMiddleware

from tunance.schemas import Request

from dashboard import db, service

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


def demo_enabled() -> bool:
    """DASHBOARD_DEMO=1 turns on the demo helpers: seeded data, live scenarios, reset."""
    return os.environ.get("DASHBOARD_DEMO") == "1"


@asynccontextmanager
async def lifespan(_app):
    # Demo mode tops the history up on every start (idempotent), so an older database gets the full data.
    if demo_enabled() or (os.environ.get("DASHBOARD_SEED") == "1" and db.count() == 0):
        service.seed_samples()
        bad = [r for r in db.list_records(limit=200) if r["decision"] == "NO_VERDICT"]
        if bad:
            print(f"\n[dashboard] WARNING: {len(bad)} record(s) have NO_VERDICT, so the engine failed on them.\n"
                  f"[dashboard] First error: {bad[0].get('error')}\n"
                  "[dashboard] Fix: pip install -r dashboard/requirements.txt, then run: python -m dashboard.demo_reset\n")
    yield


app = FastAPI(title="Tunance Dashboard", version="0.1.0", lifespan=lifespan)
app.add_middleware(SecurityHeaders)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def require_api_key(x_api_key: str | None):
    """If DASHBOARD_API_KEY is set, the agent endpoint needs a matching X-API-Key header."""
    expected = os.environ.get("DASHBOARD_API_KEY")
    if expected and not (x_api_key and hmac.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="Missing or invalid API key")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "hybrid_live", "workers": 6, "demo": demo_enabled()}


@app.get("/api/stats")
def stats():
    return db.stats()


@app.get("/api/trends")
def trends(days: int = Query(14, ge=1, le=90)):
    """Per-day value (millimes) by engine decision, for the dashboard charts."""
    return db.trends(days)


@app.post("/api/inspect")
def inspect_agent_request(req: Request, x_api_key: str | None = Header(default=None)):
    """Agent path: the host agent/gateway sends a Request and gets the stored inspection back.

    Treat any decision other than ACCEPT (including NO_VERDICT) as 'do not execute'.
    """
    require_api_key(x_api_key)
    return service.record_inspection(req, "agent")


@app.get("/api/samples")
def samples():
    return service.list_samples()


class SampleBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(max_length=64)


@app.post("/api/demo/run")
def demo_run(body: SampleBody):
    """Demo only: run one synthetic scenario through the real engine as if an agent had sent it."""
    if not demo_enabled():
        raise HTTPException(status_code=404, detail="Not found")
    try:
        req = service.load_sample(body.request_id)
    except service.InputError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return service.record_inspection(req, "agent")


@app.post("/api/demo/reset")
def demo_reset():
    """Demo only: wipe the records and reload the seeded history, so a video can be re-recorded."""
    if not demo_enabled():
        raise HTTPException(status_code=404, detail="Not found")
    db.clear()
    return {"seeded": service.seed_samples()}


@app.post("/api/manual/sample")
def manual_sample(body: SampleBody):
    """Manual path, sample mode: replay one of the recorded fixture cases."""
    try:
        req = service.load_sample(body.request_id)
    except service.InputError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return service.record_inspection(req, "manual_upload", upload_name=f"sample:{body.request_id}")


@app.post("/api/upload")
async def manual_upload(
    file: UploadFile = File(...),
    account_id: str = Form(..., max_length=40),
    amount_tnd: str = Form(..., max_length=20),
    beneficiary_rib: str = Form(..., max_length=20),
    invoice_reference: str = Form(..., max_length=40),
    kind: str = Form("facture", max_length=20),
):
    """Manual path: upload an invoice and payment details (no agent involved).

    In the current prototype the engine only replays recorded fixtures, so a new document is
    stored with decision NO_VERDICT and waits for a human. It is never auto-accepted.
    """
    content = await file.read(service.MAX_UPLOAD_BYTES + 1)
    try:
        req = service.build_manual_request(
            content=content, kind=kind, account_id=account_id, amount_tnd=amount_tnd,
            beneficiary_rib=beneficiary_rib, invoice_reference=invoice_reference)
    except service.InputError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    safe_name = Path(file.filename or "upload").name[:80]
    return service.record_inspection(req, "manual_upload", upload_name=safe_name)


@app.get("/api/inspections")
def list_inspections(
    source: Literal["agent", "manual_upload"] | None = None,
    decision: Literal["ACCEPT", "REVIEW", "REJECT", "NO_VERDICT"] | None = None,
    view: Literal["pending", "history", "all"] = "all",
    limit: int = Query(100, ge=1, le=200),
):
    return db.list_records(source=source, decision=decision, limit=limit,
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
    if not record:
        raise HTTPException(status_code=404, detail="Inspection not found")
    found = service.resolve_document(record, index)
    if not found:
        raise HTTPException(status_code=404, detail="Document not available or failed integrity check")
    path, media_type = found
    return FileResponse(path, media_type=media_type, headers={"Content-Disposition": "inline"})


class DecisionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=80)
    note: str | None = Field(default=None, max_length=1000)


@app.post("/api/inspections/{record_id}/decision")
def decide(record_id: str, body: DecisionBody):
    """Log the human decision. This never executes a payment: the engine's
    execution_allowed flag is always false, and the host system owns execution."""
    record = db.get(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Inspection not found")
    status = "approved" if body.decision == "approve" else "rejected"
    if not db.set_review(record_id, status, body.reviewer.strip(), (body.note or "").strip() or None):
        raise HTTPException(status_code=409, detail="This inspection is not awaiting review")
    return db.get(record_id)
