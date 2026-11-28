"""Frozen contracts (BUILD_PLAN §5). Changing these needs the human lead's OK."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field, field_validator

Severity = Literal["low", "med", "high", "critical"]
Decision = Literal["ALLOW", "REVIEW", "BLOCK"]
RiskLevel = Literal["low", "medium", "high", "critical"]
DocKind = Literal["invoice", "po", "rib_letter", "email", "other"]


class Transaction(BaseModel):
    id: str
    user_id: str
    amount_tnd: Decimal
    currency: str = "TND"
    beneficiary_name: str
    beneficiary_rib: str | None = None
    beneficiary_iban: str | None = None
    supplier_id: str | None = None
    purpose: str = ""
    invoice_ref: str | None = None
    po_ref: str | None = None
    requested_at: datetime
    channel: str = "agent"

    @field_validator("amount_tnd")
    @classmethod
    def _three_dp(cls, v: Decimal) -> Decimal:
        return v.quantize(Decimal("0.001"))  # TND has millimes


class DocumentIn(BaseModel):
    doc_id: str
    filename: str
    mime: str
    bytes_b64: str | None = None
    text: str | None = None
    kind: DocKind = "other"


class ToolCall(BaseModel):
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


class AssessmentRequest(BaseModel):
    request_id: str
    user_prompt: str | None = None
    transaction: Transaction | None = None
    documents: list[DocumentIn] = Field(default_factory=list)
    tool_call: ToolCall | None = None
    agent_context: dict[str, Any] | None = None


class Finding(BaseModel):
    code: str
    module: str
    severity: Severity
    confidence: float = Field(ge=0, le=1)
    evidence: str  # literal quote or field reference present in the input
    span: tuple[int, int] | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class ModuleResult(BaseModel):
    module: str
    score: float = Field(default=0, ge=0, le=100)
    findings: list[Finding] = Field(default_factory=list)
    hard_block: bool = False
    latency_ms: float = 0.0
    error: str | None = None


class ModelInfo(BaseModel):
    llm_used: bool = False
    offline: bool = True


class Verdict(BaseModel):
    request_id: str
    decision: Decision
    risk_score: float = Field(ge=0, le=100)
    risk_level: RiskLevel
    findings: list[Finding] = Field(default_factory=list)
    recommended_action: str
    human_review_required: bool
    explanation: dict[str, str] = Field(default_factory=lambda: {"fr": "", "en": ""})
    decision_token: str | None = None
    model_info: ModelInfo = Field(default_factory=ModelInfo)
    audit_hash: str = ""

    # Spec-compatible view (Tunance spec example response).
    @computed_field  # type: ignore[prop-decorator]
    @property
    def status(self) -> str:
        return {"ALLOW": "legitimate", "REVIEW": "suspicious", "BLOCK": "suspicious"}[self.decision]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def detected_anomalies(self) -> list[dict[str, str]]:
        return [{"type": f.code, "evidence": f.evidence} for f in self.findings]
