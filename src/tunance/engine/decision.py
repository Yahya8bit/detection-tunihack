"""Decision engine. Deterministic: hard rules -> noisy-OR -> thresholds.

Asymmetric trust: LLM-sourced findings are weight-capped and the final decision is never lower
than the decision computed from non-LLM findings alone.
"""
import time

from tunance.context import Context
from tunance.contracts import AssessmentRequest, Finding, ModelInfo, ModuleResult, Verdict

from . import aggregate, rules
from .config import load

_ORDER = {"ALLOW": 0, "REVIEW": 1, "BLOCK": 2}
_ACTION = {"ALLOW": "proceed", "REVIEW": "hold_for_human_review", "BLOCK": "block_pending_review"}


def run_detectors(req: AssessmentRequest, ctx: Context) -> list[ModuleResult]:
    """Sequential offline path (lane C's LangGraph graph is the parallel one). Never raises."""
    from tunance.modules import ALL

    out = []
    for m in ALL:
        t = time.perf_counter()
        try:
            r = m.run(req, ctx)
        except Exception as e:  # noqa: BLE001  a crashed detector must not become an implicit ALLOW
            r = ModuleResult(module=m.MODULE, error=f"{type(e).__name__}: {e}")
        r.latency_ms = (time.perf_counter() - t) * 1000
        out.append(r)
    return out


def _decide(findings: list[Finding], req: AssessmentRequest, results: list[ModuleResult]):
    th = load()["thresholds"]
    hb = rules.hard_blocks(findings, req)
    hard = bool(hb) or any(r.hard_block for r in results)
    score = aggregate.risk(findings)
    errored = any(r.error for r in results)  # fail toward human review, never toward ALLOW
    if hard:
        return "BLOCK", max(score, float(th["block"])), hb
    if score >= th["block"]:
        return "BLOCK", score, hb
    if score >= th["review"] or errored:
        return "REVIEW", max(score, float(th["review"])) if errored else score, hb
    return "ALLOW", score, hb


def decide(req: AssessmentRequest, results: list[ModuleResult], ctx: Context | None = None) -> Verdict:
    ctx = ctx or Context()
    findings = [f for r in results for f in r.findings]
    base = [f for f in findings if not aggregate.is_llm(f)]
    d_all, s_all, hb = _decide(findings, req, results)
    d_base, s_base, _ = _decide(base, req, results)
    decision, score = (d_all, s_all) if _ORDER[d_all] >= _ORDER[d_base] else (d_base, s_base)
    score = max(score, s_base)
    level = "critical" if decision == "BLOCK" and hb else (
        "high" if decision == "BLOCK" else "medium" if decision == "REVIEW" else "low")
    findings = sorted(findings, key=lambda f: -aggregate.weight(f) * f.confidence)
    v = Verdict(
        request_id=req.request_id, decision=decision, risk_score=min(score, 100), risk_level=level,
        findings=findings, recommended_action=_ACTION[decision],
        human_review_required=decision != "ALLOW",
        model_info=ModelInfo(llm_used=any(aggregate.is_llm(f) for f in findings), offline=ctx.offline),
    )
    v.explanation = {"fr": explain_fr(v), "en": explain_en(v)}
    return v


def assess(req: AssessmentRequest, ctx: Context | None = None) -> Verdict:
    ctx = ctx or Context()
    return decide(req, run_detectors(req, ctx), ctx)


# Template explanations: built from findings only (never raw document text). Wording: the
# *operation* is flagged, no accusation of any person (CLAUDE.md rule 13).
def explain_fr(v: Verdict) -> str:
    head = {"ALLOW": "Opération conforme : aucun signal bloquant.",
            "REVIEW": "Opération signalée : revue humaine requise.",
            "BLOCK": "Opération signalée comme suspecte : exécution bloquée en attente de revue."}
    lines = [head[v.decision], f"Score de risque : {v.risk_score:.0f}/100."]
    lines += [f"- {f.code} : {f.evidence}" for f in v.findings[:5]]
    return "\n".join(lines)


def explain_en(v: Verdict) -> str:
    head = {"ALLOW": "Operation looks consistent: no blocking signal.",
            "REVIEW": "Operation flagged: human review required.",
            "BLOCK": "Operation flagged as suspicious: execution blocked pending review."}
    lines = [head[v.decision], f"Risk score: {v.risk_score:.0f}/100."]
    lines += [f"- {f.code}: {f.evidence}" for f in v.findings[:5]]
    return "\n".join(lines)
