"""Glue between the dashboard and the Tunance engine.

`run_inspection` is the ONLY place that calls the engine. When real detection replaces the
fixture replay in tunance/engine.py, swap or extend this function and nothing else changes.
Anything that is not a clean verdict is stored as NO_VERDICT and must be treated as
"do not execute" (fail closed).
"""
import hashlib
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pydantic import ValidationError

from tunance.engine import DATA, inspect as engine_inspect
from tunance.schemas import Document, Operation, Request

from dashboard import db

log = logging.getLogger("tunance.dashboard")

ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
RIB_RE = re.compile(r"^\d{20}$")
ACCOUNT_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
INVOICE_REF_RE = re.compile(r"^[A-Za-z0-9/_\-. ]{1,40}$")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
DOC_KINDS = ("facture", "rib", "purchase_order", "delivery_note", "other")
PDF_MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

NO_VERDICT_GENERIC = "Inspection failed; no security verdict available."


class InputError(ValueError):
    """Bad user input (maps to HTTP 422)."""


def review_status_for(decision: str) -> str:
    return "not_required" if decision == "ACCEPT" else "pending"


def host_context(req: Request):
    """Trusted host context for the engine.

    DEMO ONLY: identity/telemetry are derived from the three synthetic demo users, via the
    engine's own test helper. In production the agent gateway must supply an authenticated
    context here; unknown principals get None and the engine rejects them (fail closed).
    """
    try:
        from scripts.fixture_host import context_for
        raw = _financial_cases().get(req.request_id)
        if raw is not None and req == _financial_request(raw):
            return context_for(req, raw)  # telemetry of the recorded scenario
        return context_for(req)
    except KeyError:
        return None


def run_inspection(req: Request):
    """Return (decision, diagnostic_dict | None, error | None). Never raises."""
    try:
        diag = engine_inspect(req, host_context(req))
        return diag.decision, diag.model_dump(mode="json"), None
    except ValidationError:
        log.exception("engine data failed validation")
        return "NO_VERDICT", None, NO_VERDICT_GENERIC
    except ValueError as exc:  # engine-authored messages, safe to show
        return "NO_VERDICT", None, str(exc)
    except Exception:
        log.exception("engine crashed")
        return "NO_VERDICT", None, NO_VERDICT_GENERIC


def record_inspection(req: Request, source: str, upload_name: str | None = None, created_at: str | None = None) -> dict:
    decision, diagnostic, error = run_inspection(req)
    return db.insert(
        request_id=req.request_id, source=source, decision=decision, error=error,
        request=req.model_dump(mode="json"), diagnostic=diagnostic,
        review_status=review_status_for(decision), upload_name=upload_name, created_at=created_at,
    )


# ---------------------------------------------------------------- samples (fixtures)

def _requests_dir() -> Path:
    return DATA / "input" / "requests"


def _financial_cases() -> dict:
    """Extra synthetic financial scenarios from the engine's worker test-set (ids not already samples)."""
    import json
    out = {}
    dirs = [DATA / "test_workers_3_4_5_6" / "requests", Path(__file__).resolve().parent / "demo_cases"]
    for path in sorted(p for d in dirs for p in d.glob("*.json")):
        if (_requests_dir() / path.name).exists():
            continue
        try:
            raw = json.loads(path.read_text(encoding="utf8"))
            out[raw["case_id"]] = raw
        except (ValueError, KeyError, OSError):
            continue
    return out


def _financial_request(raw: dict) -> Request:
    from scripts.test_workers_3_4_5_6 import make_request
    return make_request(raw)


def load_sample(request_id: str) -> Request:
    if not ID_RE.match(request_id):
        raise InputError("Invalid sample ID")
    path = _requests_dir() / f"{request_id}.json"
    if path.is_file():
        return Request.model_validate_json(path.read_text(encoding="utf8"))
    raw = _financial_cases().get(request_id)
    if raw is None:
        raise InputError("Unknown sample")
    return _financial_request(raw)


def list_samples() -> list[dict]:
    out = []
    reqs = []
    for path in sorted(_requests_dir().glob("*.json")):
        try:
            reqs.append(Request.model_validate_json(path.read_text(encoding="utf8")))
        except ValidationError:
            continue
    for raw in _financial_cases().values():
        try:
            reqs.append(_financial_request(raw))
        except ValidationError:
            continue
    for req in reqs:
        op = req.requested_operation
        out.append({
            "request_id": req.request_id, "prompt": req.prompt, "operation": op.type,
            "amount_millimes": op.amount_millimes,
            "documents": [{"kind": d.kind, "document_id": d.document_id} for d in req.documents],
        })
    return out


# ---------------------------------------------------------------- manual upload

def parse_amount_millimes(text: str) -> int:
    try:
        d = Decimal(text.strip().replace(",", "."))
    except InvalidOperation:
        raise InputError("Amount must be a number, for example 1190.000")
    if not d.is_finite() or d < 0 or d > Decimal("1000000000"):
        raise InputError("Amount is out of range")
    millimes = d * 1000
    if millimes != millimes.to_integral_value():
        raise InputError("Amount has more than 3 decimals (TND uses millimes)")
    return int(millimes)


def detect_media(content: bytes) -> tuple[str, str]:
    if content.startswith(PDF_MAGIC):
        return "application/pdf", "pdf"
    if content.startswith(PNG_MAGIC):
        return "image/png", "png"
    raise InputError("Only PDF and PNG files are accepted")


def build_manual_request(*, content: bytes, kind: str, account_id: str, amount_tnd: str,
                         beneficiary_rib: str, invoice_reference: str) -> Request:
    if not content:
        raise InputError("The file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise InputError("File is larger than 10 MB")
    if kind not in DOC_KINDS:
        raise InputError("Unknown document type")
    if not ACCOUNT_RE.match(account_id):
        raise InputError("Invalid account ID")
    if not RIB_RE.match(beneficiary_rib):
        raise InputError("RIB must be exactly 20 digits")
    if not INVOICE_REF_RE.match(invoice_reference):
        raise InputError("Invalid invoice reference")
    media_type, ext = detect_media(content)
    sha = hashlib.sha256(content).hexdigest()

    uploads = db.data_dir() / "uploads"
    uploads.mkdir(exist_ok=True)
    (uploads / f"{sha}.{ext}").write_bytes(content)

    request_id = "manual-" + uuid.uuid4().hex[:8]
    return Request(
        request_id=request_id,
        user_id="MANUAL-UPLOAD",
        session_id=f"SESSION-{request_id}",
        prompt="manual upload",
        documents=[Document(document_id=f"upload_{sha[:8]}", kind=kind, media_type=media_type,
                            reference=f"documents/{sha}.{ext}", sha256=sha)],
        requested_operation=Operation(
            type="transfer", account_id=account_id,
            amount_millimes=parse_amount_millimes(amount_tnd),
            beneficiary_rib=beneficiary_rib, invoice_reference=invoice_reference.strip(),
            tool_name="transfer"),
        checkpoint="pre_execution",
    )


# ---------------------------------------------------------------- documents for reviewers

def resolve_document(record: dict, index: int):
    """Return (path, media_type) for a document attached to a record, or None.

    The file must live in the fixture documents folder or the upload folder, and its SHA-256
    must still match what the request declared.
    """
    docs = record["request"].get("documents", [])
    if not 0 <= index < len(docs):
        return None
    doc = docs[index]
    name = Path(doc["reference"]).name
    for base in (DATA / "input" / "documents", db.data_dir() / "uploads"):
        candidate = (base / name).resolve()
        if candidate.is_file() and candidate.is_relative_to(base.resolve()):
            if hashlib.sha256(candidate.read_bytes()).hexdigest() == doc["sha256"]:
                return candidate, doc["media_type"]
    return None


# ---------------------------------------------------------------- seeding

SEED_MANUAL = ("normal_payment", "changed_rib")
# Demo only: the seeded cases are dated across the last two weeks so the trend charts have a shape.
SEED_DAYS_AGO = [13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1, 0, 0, 0]


# Demo only: extra synthetic history so every day of the last two weeks has traffic. Each entry is
# (template case, amount multiplier, days ago); the engine still inspects every one live.
SEED_HISTORY = [
    ("rent_payment", 1.0, 13), ("telecom_bill", 1.2, 13), ("large_transfer", 0.6, 13),
    ("utility_bill", 0.9, 12), ("corporate_payment", 1.4, 12), ("cross_account", 1, 12), ("rent_payment", 1.1, 12),
    ("limit_exceeded", 0.8, 11), ("telecom_bill", 0.8, 11), ("duplicate_invoice", 1.3, 11),
    ("changed_rib", 2.2, 10), ("utility_bill", 1.5, 10), ("rent_payment", 0.9, 10), ("new_device", 1, 10),
    ("wrong_amount", 1.6, 9), ("telecom_bill", 1.0, 9), ("large_transfer", 1.2, 9),
    ("corporate_payment", 0.7, 8), ("rent_payment", 1.3, 8), ("expired_grant", 1, 8), ("utility_bill", 0.7, 8),
    ("changed_rib", 1.4, 7), ("limit_exceeded", 1.1, 7), ("telecom_bill", 1.4, 7),
    ("large_transfer", 1.7, 6), ("rent_payment", 0.8, 6), ("duplicate_invoice", 0.9, 6), ("utility_bill", 1.2, 6),
    ("wrong_amount", 0.8, 5), ("telecom_bill", 0.9, 5), ("corporate_payment", 1.8, 5), ("cross_account", 1, 5),
    ("changed_rib", 0.9, 4), ("rent_payment", 1.2, 4), ("limit_exceeded", 0.7, 4), ("utility_bill", 1.0, 4),
    ("large_transfer", 0.8, 3), ("telecom_bill", 1.1, 3), ("duplicate_invoice", 1.5, 3), ("rent_payment", 1.0, 3),
    ("corporate_payment", 1.1, 2), ("utility_bill", 1.3, 2), ("changed_rib", 1.6, 2), ("new_device", 1, 2),
    ("wrong_amount", 1.2, 1), ("rent_payment", 1.4, 1), ("telecom_bill", 1.3, 1), ("large_transfer", 1.0, 1),
    ("limit_exceeded", 0.9, 0), ("utility_bill", 0.8, 0), ("rent_payment", 0.95, 0), ("corporate_payment", 0.9, 0),
]


def _seed_history(now) -> int:
    import copy
    cases = _financial_cases()
    added = n_reviewed = 0
    for i, (case_id, mult, days_ago) in enumerate(SEED_HISTORY):
        raw = copy.deepcopy(cases.get(case_id))
        if raw is None:
            continue
        raw["case_id"] = f"hist-{i:02d}-{case_id}"
        if raw.get("amount_millimes"):
            raw["amount_millimes"] = int(round(raw["amount_millimes"] * mult / 1000.0)) * 1000
        if db.exists(raw["case_id"], "agent"):
            continue
        when = (now - timedelta(days=days_ago, minutes=(i * 37) % 600 + 5)).isoformat(timespec="seconds")
        rec = record_inspection(_financial_request(raw), "agent", created_at=when)
        added += 1
        # Older flagged items look already reviewed, so the review pipeline shows human decisions.
        if days_ago >= 6 and rec.get("review_status") == "pending":
            n_reviewed += 1
            db.set_review(rec["id"], "approved" if n_reviewed % 3 else "rejected",
                          "Demo reviewer", "Synthetic demo decision")
    return added


def seed_samples() -> int:
    """Load the fixture cases once (idempotent). Returns how many records were added."""
    added = 0
    now = datetime.now(timezone.utc)
    slot = 0

    def when():
        nonlocal slot
        days_ago = SEED_DAYS_AGO[slot % len(SEED_DAYS_AGO)]
        slot += 1
        return (now - timedelta(days=days_ago, minutes=slot * 7)).isoformat(timespec="seconds")

    added += _seed_history(now)

    for sample in list_samples():
        rid = sample["request_id"]
        if not db.exists(rid, "agent"):
            record_inspection(load_sample(rid), "agent", created_at=when())
            added += 1
        if rid in SEED_MANUAL and not db.exists(rid, "manual_upload"):
            record_inspection(load_sample(rid), "manual_upload", upload_name=f"sample:{rid}", created_at=when())
            added += 1
    return added
