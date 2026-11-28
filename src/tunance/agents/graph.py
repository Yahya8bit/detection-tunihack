"""LangGraph pipeline: normalize -> detectors (parallel fan-out) -> verify -> engine -> explain.

Own contribution. The deterministic engine (engine/decision.py) decides; nothing in this graph can lower a
decision. `engine.decision.assess` stays as the plain sequential offline path; this graph is the parallel one and
must return the same decision (tests/test_graph.py).

verify: a finding's evidence must literally occur in the input or in extracted fields. LLM-sourced findings that
fail are DROPPED and logged. Deterministic findings that fail are KEPT (flagged meta.unverified + logged): dropping a
rule hit because *our* haystack misses another lane's extraction format would silently lower risk, which asymmetric
trust forbids.
explain: the LLM sees finding codes/severity/confidence only -- never raw document text and never evidence quotes
(evidence may be attacker-controlled text). Offline / any failure -> French template from the engine.
"""
from __future__ import annotations

import json
import operator
import re
import time
import unicodedata
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from tunance.agents import llm
from tunance.context import Context
from tunance.contracts import AssessmentRequest, Finding, ModuleResult, Verdict
from tunance.engine import aggregate, decision
from tunance.modules import ALL
from tunance.modules.prompt_security import doc_views


class State(TypedDict, total=False):
    req: AssessmentRequest
    ctx: Context
    texts: list[str]
    results: Annotated[list[ModuleResult], operator.add]
    checked: list[ModuleResult]
    dropped: list[dict[str, Any]]
    verdict: Verdict


def _compact(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(s))).casefold()


def normalize(state: State) -> dict:
    req = state["req"]
    texts = [req.user_prompt or ""] + [t for d in req.documents for _, t in doc_views(d)]  # evidence may quote any view
    for part in (req.transaction, req.tool_call):
        if part is not None:
            texts.append(part.model_dump_json())
    if req.agent_context:
        texts.append(json.dumps(req.agent_context, ensure_ascii=False, default=str))
    return {"texts": [t for t in texts if t]}


def _detector(mod):
    def node(state: State) -> dict:
        t = time.perf_counter()
        try:
            r = mod.run(state["req"], state["ctx"])
        except Exception as e:  # noqa: BLE001  a crashed detector must never become an implicit ALLOW
            r = ModuleResult(module=mod.MODULE, error=f"{type(e).__name__}: {e}")
        r.latency_ms = (time.perf_counter() - t) * 1000
        return {"results": [r]}

    node.__name__ = f"det_{mod.MODULE}"
    return node


_ROOTS = ("tool_call", "transaction", "agent_context", "user_prompt", "documents")


def evidence_ok(f: Finding, haystack: str, req: AssessmentRequest) -> bool:
    """Literal-occurrence check. Quoted pieces 'x' are checked individually; bare field paths need the root present."""
    ev = f.evidence
    if not ev:
        return False
    pieces = re.findall(r"'([^']+)'", ev)
    if pieces:
        return all(_compact(p) in haystack for p in pieces)
    if _compact(ev) in haystack:
        return True
    root = re.match(r"(\w+)[.\[=]", ev)
    return bool(root and root.group(1) in _ROOTS and getattr(req, root.group(1), None))


def verify(state: State) -> dict:
    req, results = state["req"], state["results"]
    det_meta = " ".join(
        str(v) for r in results for f in r.findings if not aggregate.is_llm(f) for v in f.meta.values()
        if isinstance(v, (str, int, float)))
    hay = _compact(" ".join(state["texts"]) + " " + det_meta)
    dropped, out = [], []
    for r in results:
        keep = []
        for f in r.findings:
            if evidence_ok(f, hay, req):
                keep.append(f)
                continue
            rec = {"code": f.code, "module": f.module, "evidence": f.evidence[:200], "llm": aggregate.is_llm(f)}
            dropped.append(rec)
            if aggregate.is_llm(f):
                continue  # hallucinated evidence: drop
            f.meta["unverified"] = True
            keep.append(f)
        out.append(r.model_copy(update={"findings": keep}))
    return {"checked": out, "dropped": dropped}


def _decide(state: State) -> dict:
    return {"verdict": decision.decide(state["req"], state["checked"], state["ctx"])}


SYSTEM = ("Tu rédiges, en français, une synthèse de 2 phrases maximum pour un analyste financier à partir d'une liste "
          "de signaux de sécurité (codes, gravité, confiance) et de la décision. Parle de l'opération (jamais d'une "
          "personne), sans accusation. N'invente aucun fait. Ne change pas la décision.")


def explain(state: State) -> dict:
    v: Verdict = state["verdict"]
    sig = [{"code": f.code, "severity": f.severity, "confidence": round(f.confidence, 2)} for f in v.findings[:8]]
    prompt = json.dumps({"decision": v.decision, "risk_score": v.risk_score, "signals": sig}, ensure_ascii=False)
    text = llm.complete(prompt, system=SYSTEM, fallback="").strip()[:600]
    if text:
        v.explanation["fr"] += f"\nSynthèse : {text}"
        v.model_info.llm_used = True
    return {"verdict": v}


def build():
    g = StateGraph(State)
    g.add_node("normalize", normalize)
    g.add_node("verify", verify)
    g.add_node("engine", _decide)
    g.add_node("explain", explain)
    g.add_edge(START, "normalize")
    for m in ALL:
        g.add_node(f"det_{m.MODULE}", _detector(m))
        g.add_edge("normalize", f"det_{m.MODULE}")
        g.add_edge(f"det_{m.MODULE}", "verify")
    g.add_edge("verify", "engine")
    g.add_edge("engine", "explain")
    g.add_edge("explain", END)
    return g.compile()


_GRAPH = None


def assess_graph(req: AssessmentRequest, ctx: Context | None = None) -> tuple[Verdict, list[dict[str, Any]]]:
    """Run the graph. Returns (verdict, dropped-evidence log). Falls back to the sequential path on graph failure."""
    global _GRAPH
    ctx = ctx or Context(offline=llm.offline())
    try:
        _GRAPH = _GRAPH or build()
        out = _GRAPH.invoke({"req": req, "ctx": ctx})
        return out["verdict"], out.get("dropped", [])
    except Exception:  # noqa: BLE001  never lose an assessment because the orchestrator broke
        return decision.assess(req, ctx), []


def assess(req: AssessmentRequest, ctx: Context | None = None) -> Verdict:
    """Entry point lane A's server/service.py imports (`tunance.agents.graph.assess`)."""
    return assess_graph(req, ctx)[0]
