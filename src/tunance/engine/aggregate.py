"""Noisy-OR aggregation with hand-set weights. Monotone: adding a finding never lowers risk."""
from tunance.contracts import Finding

from .config import UNKNOWN_CODE_WEIGHT, load


def is_llm(f: Finding) -> bool:
    return bool(f.meta.get("llm")) or f.module.endswith("_llm")


def weight(f: Finding) -> float:
    cfg = load()
    w = cfg["codes"].get(f.code, UNKNOWN_CODE_WEIGHT)
    return min(w, cfg["llm_weight_cap"]) if is_llm(f) else w


def risk(findings: list[Finding]) -> float:
    p = 1.0
    for f in findings:
        p *= 1 - weight(f) * f.confidence
    return round(100 * (1 - p), 2)
