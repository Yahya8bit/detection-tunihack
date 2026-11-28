import json
from pathlib import Path

from .models import (
    AssessmentRequest,
    DocumentIn,
    Finding,
    ModelInfo,
    ModuleResult,
    ToolCall,
    Transaction,
    Verdict,
)

__all__ = ["AssessmentRequest", "DocumentIn", "Finding", "ModelInfo", "ModuleResult", "ToolCall",
           "Transaction", "Verdict", "export_schemas"]


def export_schemas(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for m in (AssessmentRequest, Verdict, Finding, ModuleResult):
        (out / f"{m.__name__}.json").write_text(json.dumps(m.model_json_schema(), indent=2))
