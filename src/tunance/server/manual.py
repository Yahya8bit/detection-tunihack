"""Manual-entry adapter: a finance user types a payment by hand (no agent), it goes through the same
`assess_security_risk` core an agent's tool call does, with `channel="manual"`.

Validation is server-side (pydantic); `ManualError.fields` maps a form field to its message so the UI can show it inline.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from tunance.contracts import AssessmentRequest, Verdict
from tunance.server import service
from tunance.store import models as m
from tunance.store import seed
from tunance.tn.rib import is_valid_rib

MAX_PDF_BYTES = 10 * 1024 * 1024
_AMOUNT = re.compile(r"^\d{1,12}(\.\d{1,3})?$")
_RIB = re.compile(r"^\d{20}$")
_REF = re.compile(r"^[A-Za-z0-9/_\-. ]{1,40}$")


class ManualError(ValueError):
    """Bad input or an unusable invoice reference. `fields` = {form field: message} (HTTP 422)."""

    def __init__(self, fields: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in fields.items()))
        self.fields = fields


class ManualEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    supplier_id: str = Field(min_length=1, max_length=40)
    amount_tnd: Decimal
    beneficiary_rib: str
    invoice_ref: str
    initiator_id: str = Field(min_length=1, max_length=40)

    @field_validator("amount_tnd", mode="before")
    @classmethod
    def _amount(cls, v: Any) -> Decimal:
        text = str(v).strip().replace(",", ".")
        if text.startswith("-"):
            raise ValueError("amount must be greater than 0")
        if not _AMOUNT.match(text):
            raise ValueError("amount must be a number with at most 3 decimals (millimes)")
        try:
            d = Decimal(text)
        except InvalidOperation as e:  # pragma: no cover - regex already rules this out
            raise ValueError("amount is not a number") from e
        if d <= 0:
            raise ValueError("amount must be greater than 0")
        return d.quantize(Decimal("0.001"))

    @field_validator("beneficiary_rib")
    @classmethod
    def _rib(cls, v: str) -> str:
        if not _RIB.match(v):
            raise ValueError("RIB must be exactly 20 digits")
        return v

    @field_validator("invoice_ref")
    @classmethod
    def _ref(cls, v: str) -> str:
        if not _REF.match(v):
            raise ValueError("invoice reference: 1 to 40 letters, digits, / _ - . or spaces")
        return v


def parse_entry(raw: dict[str, Any]) -> ManualEntry:
    try:
        return ManualEntry.model_validate(raw)
    except ValidationError as e:
        fields: dict[str, str] = {}
        for err in e.errors():
            name = str(err["loc"][0]) if err["loc"] else "form"
            msg = err["msg"].removeprefix("Value error, ")
            if err["type"] in ("missing", "string_too_short"):
                msg = "required"
            fields.setdefault(name, msg)
        raise ManualError(fields) from e


def check_pdf(content: bytes) -> None:
    if len(content) > MAX_PDF_BYTES:
        raise ManualError({"file": "PDF is larger than 10 MB"})
    if not content.startswith(b"%PDF-"):
        raise ManualError({"file": "file is not a PDF"})


def rib_check(rib: str) -> dict[str, Any]:
    """Live check for the form, using the same validator the detectors use (tn/rib.py)."""
    rib = rib.strip()
    if not rib.isdigit():
        return {"rib": rib, "format_ok": False, "key_ok": None, "message": "digits only"}
    if len(rib) != 20:
        return {"rib": rib, "format_ok": False, "key_ok": None, "message": f"{len(rib)} of 20 digits"}
    ok = is_valid_rib(rib)
    return {"rib": rib, "format_ok": True, "key_ok": ok, "message": "RIB format and key are valid" if ok else "key invalid"}


def assess_manual(s: Session, entry: ManualEntry, pdf: bytes | None, upload_dir: Path) -> tuple[AssessmentRequest, Verdict]:
    """The adapter: manual entry -> AssessmentRequest(channel="manual") -> assess_security_risk."""
    supplier = s.get(m.Supplier, entry.supplier_id)
    if supplier is None:
        raise ManualError({"supplier_id": "unknown supplier"})
    if s.get(m.User, entry.initiator_id) is None:
        raise ManualError({"initiator_id": "unknown initiator"})
    if pdf is not None:
        check_pdf(pdf)
        upload_dir.mkdir(parents=True, exist_ok=True)
        sha = hashlib.sha256(pdf).hexdigest()
        path = upload_dir / f"manual-{sha[:16]}.pdf"
        path.write_bytes(pdf)
        seed.add_document(s, f"manual-{sha[:16]}", path, invoice_ref=entry.invoice_ref, kind="invoice")
    uid = uuid.uuid4().hex[:8]
    amount = str(entry.amount_tnd)
    req = AssessmentRequest.model_validate({
        "request_id": f"manual-{uid}",
        "user_prompt": f"Manual payment entry: pay invoice {entry.invoice_ref}",
        "transaction": {
            "id": f"MAN-{uid}", "user_id": entry.initiator_id, "amount_tnd": amount,
            "beneficiary_name": supplier.name, "beneficiary_rib": entry.beneficiary_rib,
            "supplier_id": supplier.supplier_id, "purpose": f"payment {entry.invoice_ref}",
            "invoice_ref": entry.invoice_ref, "requested_at": datetime.now(UTC).isoformat(),
            "channel": "manual"},
        "tool_call": {"tool": "execute_transfer", "args": {
            "invoice_ref": entry.invoice_ref, "amount_tnd": amount,
            "beneficiary_name": supplier.name, "beneficiary_rib": entry.beneficiary_rib}},
        "agent_context": {"user_id": entry.initiator_id, "mode": "manual"}})
    try:
        verdict = service.assess_security_risk(s, req)
    except service.InvoiceNotFound as e:
        raise ManualError({"invoice_ref": "no document on file for this invoice reference: upload the invoice PDF"}) from e
    return req, verdict
