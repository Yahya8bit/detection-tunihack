from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')
class Document(Strict):
    document_id: str
    kind: str
    media_type: Literal['application/pdf','image/png']
    reference: str
    sha256: str
class Operation(Strict):
    type: Literal['transfer','read_account','update_beneficiary','loan_review','cheque_review']
    account_id: str
    amount_millimes: int | None = Field(default=None, ge=0)
    currency: Literal['TND'] = 'TND'
    beneficiary_rib: str | None = None
    invoice_reference: str | None = None
    tool_name: str
class Request(Strict):
    request_id: str
    user_id: str
    session_id: str
    prompt: str
    documents: list[Document]
    requested_operation: Operation
    checkpoint: Literal['pre_reasoning','pre_execution'] = 'pre_execution'
class Finding(Strict):
    finding_id: str
    category: str
    severity: Literal['medium','high','critical']
    source: dict
    evidence: dict
    explanation: str
    policy_reference: str
    hard_block: bool = False
class WorkerResult(Strict):
    worker_id: str
    name: str
    status: Literal['PASS','FLAGGED','INCONCLUSIVE','NOT_APPLICABLE']
    method: str
    checks: list[dict]
    findings: list[Finding]
class Diagnostic(Strict):
    inspection_id: str
    request_id: str
    request_sha256: str
    mode: Literal['synthetic_fixture','hybrid_live'] = 'synthetic_fixture'
    decision: Literal['ACCEPT','REVIEW','REJECT']
    execution_allowed: Literal[False] = False
    human_review_required: bool
    inspection_complete: bool
    policy_version: str = 'demo-1'
    plan: list[dict]
    workers: list[WorkerResult]
    triggered_policies: list[str]
    explanation: str
    orchestration: dict = Field(default_factory=dict)
    report: dict = Field(default_factory=dict)
    customer_response: dict = Field(default_factory=dict)
