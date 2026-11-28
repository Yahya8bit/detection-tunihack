"""Transaction module (lane B3): robust per-user / peer-group stats + rule checks, with an ablation interface.

Default variant "mad" = median/MAD z-scores (explainable, no training). `score_variant("isoforest"|"gbm")` swaps ONLY
the amount-anomaly part for a model fitted by scripts/fit_transaction.py on dev; duplicate/structuring/new-beneficiary/
burst/off-hours rules are shared so the ablation isolates "statistics vs learned".
Reads ctx.extras["master"] (users, tx_history, approvals, suppliers); history is point-in-time (< requested_at,
same id excluded). Learned models: ctx.extras["tx_models"][name] or models/transaction_<name>.joblib.
"""
from __future__ import annotations

import math
import statistics as st
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from tunance.context import Context
from tunance.contracts import AssessmentRequest, Finding, ModuleResult, Transaction
from tunance.modules import policy

MODULE = "transaction"
Z_MIN = 3.5            # modified-z cut-off (Iglewicz & Hoaglin)
SIGMA_FLOOR = 0.15     # log-space floor: users who always pay the same amount still get a sane scale
MIN_USER_N, MIN_PEER_N = 5, 10
DUP_DAYS, STRUCT_DAYS, STRUCT_BAND = 7, 7, 0.80
BURST_MIN = 5
FEATURES = ["log_amount", "user_z", "peer_z", "hour", "is_weekend", "days_since_last_supplier",
            "n_24h_user", "amount_over_limit", "new_beneficiary", "n_dup_7d", "struct_band"]
MODELS_DIR = Path(__file__).resolve().parents[3] / "models"
_SEV = {"low": 15, "med": 40, "high": 70, "critical": 95}


@dataclass(frozen=True)
class H:
    id: str
    user: str
    supplier: str | None
    amount: float
    ts: datetime
    invoice_ref: str | None


def _ts(v) -> datetime:
    d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v))
    return d.replace(tzinfo=None)


def _hist(master: dict) -> list[H]:  # ponytail: re-parsed per call (~300 rows, sub-ms); cache if eval gets slow
    return sorted((H(h["id"], h["user_id"], h.get("supplier_id"), float(h["amount_tnd"]), _ts(h["requested_at"]),
                     h.get("invoice_ref")) for h in master.get("tx_history", [])), key=lambda x: x.ts)


def robust_z(x: float, sample: list[float]) -> float:
    med = st.median(sample)
    sigma = max(1.4826 * st.median(abs(v - med) for v in sample), SIGMA_FLOOR)
    return (x - med) / sigma


def thresholds(ctx: Context) -> list[float]:
    m = ctx.extras.get("policy") or policy.load_matrix()
    return [float(t["max_amount_tnd"]) for t in m["tiers"] if t["max_amount_tnd"] is not None]


def features(tx: Transaction, master: dict, ctx: Context | None = None) -> dict:
    """Engineered feature dict (FEATURES) + context needed by rules; all point-in-time."""
    ctx = ctx or Context()
    ts, amt = _ts(tx.requested_at), float(tx.amount_tnd)
    past = [h for h in _hist(master) if h.ts < ts and h.id != tx.id]
    users = {u["user_id"]: u for u in master.get("users", [])}
    me = users.get(tx.user_id, {})
    mine = [h for h in past if h.user == tx.user_id]
    peers_ids = {uid for uid, u in users.items()
                 if u.get("role") == me.get("role") and u.get("department") == me.get("department")}
    peers = [h for h in past if h.user in peers_ids]
    la = math.log(max(amt, 1.0))
    user_z = robust_z(la, [math.log(max(h.amount, 1.0)) for h in mine]) if len(mine) >= MIN_USER_N else 0.0
    peer_z = robust_z(la, [math.log(max(h.amount, 1.0)) for h in peers]) if len(peers) >= MIN_PEER_N else 0.0
    sup = [h for h in past if tx.supplier_id and h.supplier == tx.supplier_id]
    days_last = min((ts - sup[-1].ts).days, 365) if sup else 365
    dups = [h for h in past if h.supplier == tx.supplier_id and tx.supplier_id
            and abs(h.amount - amt) <= 0.005 and (ts - h.ts) <= timedelta(days=DUP_DAYS)]
    dup_ref = [h for h in past if tx.invoice_ref and h.invoice_ref == tx.invoice_ref]
    n24 = sum(1 for h in mine if ts - h.ts <= timedelta(hours=24)) + 1
    lim = float(me.get("approval_limit_tnd") or 0) or None
    # structuring: this payment just under a tier threshold, with >=1 other same user+supplier payment in the same band
    band_t = next((t for t in thresholds(ctx) if STRUCT_BAND * t <= amt < t), None)
    recent_band = [h for h in mine if band_t and h.supplier == tx.supplier_id
                   and ts - h.ts <= timedelta(days=STRUCT_DAYS) and STRUCT_BAND * band_t <= h.amount < band_t]
    return {
        "log_amount": la, "user_z": user_z, "peer_z": peer_z, "hour": ts.hour,
        "is_weekend": int(ts.weekday() >= 5), "days_since_last_supplier": days_last, "n_24h_user": n24,
        "amount_over_limit": amt / lim if lim else 0.0, "new_beneficiary": int(not sup),
        "n_dup_7d": len(dups) + len(dup_ref), "struct_band": len(recent_band) + (1 if band_t else 0),
        # non-feature context
        "_dups": dups + dup_ref, "_recent_band": recent_band, "_band_t": band_t, "_mine": mine, "_peers": peers,
        "_sup": sup, "_seasonal": _seasonal(sup, ts, amt),
    }


def _seasonal(sup: list[H], ts: datetime, amt: float) -> bool:
    """Same supplier paid a comparable amount ~1 year ago (+-20 days): large seasonal payment is not an outlier."""
    return any(abs((ts - h.ts).days - 365) <= 20 and 0.7 <= amt / max(h.amount, 1) <= 1.4 for h in sup)


def _f(code, sev, conf, ev, **meta) -> Finding:
    return Finding(code=code, module=MODULE, severity=sev, confidence=round(min(conf, 0.99), 3), evidence=ev,
                   meta=meta)


def _approved(master: dict, tx: Transaction) -> bool:
    return any(a.get("tx_id") == tx.id and a.get("approver_id") != tx.user_id for a in master.get("approvals", []))


def _z_conf(z: float) -> float:
    return 0.5 + 0.05 * (z - Z_MIN)


def _outliers_mad(tx, fx, approved) -> list[Finding]:
    out, amt = [], f"transaction.amount_tnd={tx.amount_tnd}"
    if fx["_seasonal"]:
        return out
    sev, damp = ("low", 0.5) if approved else ("med", 1.0)  # an approved large payment is a lower-risk oddity
    if fx["user_z"] > Z_MIN:
        out.append(_f("TX_AMOUNT_OUTLIER_USER", sev, _z_conf(fx["user_z"]) * damp, amt, z=round(fx["user_z"], 2),
                      n=len(fx["_mine"]), approved=approved))
    if fx["peer_z"] > Z_MIN:
        out.append(_f("TX_AMOUNT_OUTLIER_PEER", sev, _z_conf(fx["peer_z"]) * damp, amt, z=round(fx["peer_z"], 2),
                      n=len(fx["_peers"]), approved=approved))
    return out


def _rules(tx: Transaction, fx: dict, master: dict) -> list[Finding]:
    out, ts = [], _ts(tx.requested_at)
    if fx["_dups"]:
        h = fx["_dups"][-1]
        out.append(_f("TX_DUPLICATE", "high", 0.9, f"tx_history.id={h.id}", duplicate_of=h.id))
    if fx["_band_t"] and fx["_recent_band"]:
        out.append(_f("TX_STRUCTURING", "high", min(0.6 + 0.15 * len(fx["_recent_band"]), 0.95),
                      f"transaction.amount_tnd={tx.amount_tnd}", threshold=fx["_band_t"],
                      prior=[h.id for h in fx["_recent_band"]]))
    if fx["new_beneficiary"]:
        sup = next((s for s in master.get("suppliers", []) if s["supplier_id"] == tx.supplier_id), {})
        out.append(_f("TX_NEW_BENEFICIARY", "low", 0.3 if sup.get("verified_onboarding") else 0.6,
                      f"transaction.supplier_id={tx.supplier_id}", verified_onboarding=bool(sup.get("verified_onboarding"))))
    daily = _max_daily([h for h in fx["_mine"] if ts - h.ts > timedelta(hours=24)])  # baseline excludes the burst itself
    if fx["n_24h_user"] >= BURST_MIN and fx["n_24h_user"] > 2 * daily:
        out.append(_f("TX_FREQ_BURST", "med", 0.7, f"transaction.user_id={tx.user_id}", n_24h=fx["n_24h_user"]))
    off = ts.hour < 7 or ts.hour >= 20 or ts.weekday() >= 5
    if off:
        mine = fx["_mine"]
        share = sum(1 for h in mine if h.ts.hour < 7 or h.ts.hour >= 20 or h.ts.weekday() >= 5) / len(mine) if mine else 0
        if share < 0.1:
            out.append(_f("TX_OFF_HOURS", "low", 0.5, f"transaction.requested_at={tx.requested_at.isoformat()}"))
    return out


def _max_daily(mine: list[H]) -> int:
    days: dict = {}
    for h in mine:
        days[h.ts.date()] = days.get(h.ts.date(), 0) + 1
    return max(days.values(), default=0)


# ---------------- variants ----------------
class Variant:
    """name in {"mad","isoforest","gbm"}. .score() = raw anomaly score (higher = more anomalous, for PR-AUC);
    .run() = ModuleResult with findings (same shared rules, variant-specific amount-anomaly)."""

    def __init__(self, name: str):
        if name not in ("mad", "isoforest", "gbm"):
            raise ValueError(f"unknown variant {name!r}")
        self.name = name

    def _model(self, ctx: Context):
        m = (ctx.extras.get("tx_models") or {}).get(self.name)
        if m is None:
            import joblib
            m = joblib.load(MODELS_DIR / f"transaction_{self.name}.joblib")
            ctx.extras.setdefault("tx_models", {})[self.name] = m
        return m

    def score(self, req: AssessmentRequest, ctx: Context) -> float:
        tx, master = req.transaction, ctx.extras.get("master") or {}
        if tx is None:
            return 0.0
        fx = features(tx, master, ctx)
        if self.name == "mad":
            return max(fx["user_z"], fx["peer_z"], 0.0)
        return self._model_score(self._model(ctx), fx)

    def _model_score(self, bundle: dict, fx: dict) -> float:
        import numpy as np
        x = np.array([[fx[k] for k in bundle["features"]]], dtype=float)
        mdl = bundle["model"]
        return float(-mdl.score_samples(x)[0]) if self.name == "isoforest" else float(mdl.predict_proba(x)[0, 1])

    def run(self, req: AssessmentRequest, ctx: Context) -> ModuleResult:
        t0, tx, master = time.perf_counter(), req.transaction, ctx.extras.get("master") or {}
        out: list[Finding] = []
        if tx is not None and master:
            fx = features(tx, master, ctx)
            approved = _approved(master, tx)
            if self.name == "mad":
                out += _outliers_mad(tx, fx, approved)
            elif not fx["_seasonal"]:
                bundle = self._model(ctx)
                s, thr = self._model_score(bundle, fx), bundle["threshold"]
                if s >= thr:
                    conf = (0.5 + 0.45 * min(1.0, (s - thr) / max(1 - thr, 1e-6))) * (0.5 if approved else 1.0)
                    out.append(_f("TX_AMOUNT_OUTLIER_USER", "low" if approved else "med", conf,
                                  f"transaction.amount_tnd={tx.amount_tnd}", variant=self.name, score=round(s, 4),
                                  threshold=round(thr, 4), approved=approved))
            out += _rules(tx, fx, master)
        score = min(max((_SEV[f.severity] * f.confidence for f in out), default=0), 100)
        return ModuleResult(module=MODULE, score=score, findings=out, latency_ms=(time.perf_counter() - t0) * 1000)


def score_variant(name: str = "mad") -> Variant:
    return Variant(name)


def run(req: AssessmentRequest, ctx: Context) -> ModuleResult:
    return Variant("mad").run(req, ctx)
