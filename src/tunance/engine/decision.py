"""STUB decision engine (lane A replaces). Deterministic; LLM can never lower risk."""
from tunance.context import Context
from tunance.contracts import AssessmentRequest, ModelInfo, Verdict
from tunance.modules import ALL


def assess(req: AssessmentRequest, ctx: Context | None = None) -> Verdict:
    ctx = ctx or Context()
    results = [m.run(req, ctx) for m in ALL]
    findings = [f for r in results for f in r.findings]
    hard = any(r.hard_block for r in results)
    score = max([r.score for r in results], default=0)
    decision = "BLOCK" if hard or score >= 70 else "REVIEW" if score >= 35 else "ALLOW"
    return Verdict(
        request_id=req.request_id, decision=decision, risk_score=score,
        risk_level="low" if score < 35 else "medium" if score < 70 else "high",
        findings=findings,
        recommended_action={"ALLOW": "proceed", "REVIEW": "hold_for_human_review",
                            "BLOCK": "block_pending_review"}[decision],
        human_review_required=decision != "ALLOW",
        model_info=ModelInfo(llm_used=False, offline=ctx.offline),
    )
