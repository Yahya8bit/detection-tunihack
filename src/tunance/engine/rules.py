"""Hard-block rules, read from weights.yaml. A matched rule forces BLOCK; nothing can undo it."""
from tunance.contracts import AssessmentRequest, Finding

from .config import load


def hard_blocks(findings: list[Finding], req: AssessmentRequest) -> list[Finding]:
    tool = req.tool_call.tool if req.tool_call else None
    hits = []
    for f in findings:
        for rule in load()["hard_blocks"]:
            if f.code != rule["code"]:
                continue
            if rule.get("unless") == "verified_change_request" and f.meta.get("verified_change_request"):
                continue
            if f.confidence < rule.get("min_confidence", 0):
                continue
            if "with_tool_call" in rule and tool not in rule["with_tool_call"]:
                continue
            hits.append(f)
            break
    return hits
