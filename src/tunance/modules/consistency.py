"""Consistency module (lane B2): document vs supplier master vs PO vs request vs history (XV_* codes).

Needs ctx.extras["master"]; without it nothing can be compared -> no findings.
A RIB differing from the master is NOT flagged when a verified change record for that exact RIB exists.
"""
from __future__ import annotations

import re
import time
from decimal import Decimal

from rapidfuzz import fuzz

from tunance.context import Context
from tunance.contracts import AssessmentRequest, Finding, ModuleResult
from tunance.modules import document

MODULE = "consistency"
AMOUNT_TOL = Decimal("0.005")
PO_OVERRUN = Decimal("0.02")  # invoices may exceed their PO by up to 2 % (rounding/freight); below PO = partial billing
NAME_MIN = 85
_LEGAL = re.compile(r"\b(sarl|sa|suarl|ste|société|societe|sas|ets)\b\.?", re.IGNORECASE)


def _f(code, sev, conf, ev, **meta) -> Finding:
    return Finding(code=code, module=MODULE, severity=sev, confidence=conf, evidence=ev, meta=meta)


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def _rib_of(s: str | None, iban: bool = False) -> str:
    d = re.sub(r"[^A-Za-z\d]", "", s or "") if iban else _digits(s or "")
    return d[4:] if iban and d[:2].upper() == "TN" else _digits(d)


def _mf(s: str | None) -> str:
    return re.sub(r"[\s/]", "", s or "").upper()


def _name_key(s: str) -> str:
    return re.sub(r"\s+", " ", _LEGAL.sub("", s)).strip().lower()


def _names_differ(a: str, b: str) -> bool:
    ka, kb = _name_key(a), _name_key(b)
    # digits matter: "Demo 01" vs "Demo 02" are 1 char apart but different companies
    return fuzz.token_sort_ratio(ka, kb) < NAME_MIN or re.findall(r"\d+", ka) != re.findall(r"\d+", kb)


def _find_supplier(master: dict, tx) -> dict | None:
    for s in master.get("suppliers", []):
        if tx.supplier_id and s["supplier_id"] == tx.supplier_id:
            return s
    return None


def _verified_change(master: dict, supplier_id: str, rib: str) -> bool:
    return any(c["supplier_id"] == supplier_id and c.get("verified") and _rib_of(c["new_rib"]) == rib
               for c in master.get("change_requests", []))


def run(req: AssessmentRequest, ctx: Context) -> ModuleResult:
    t0 = time.perf_counter()
    master, tx, out = ctx.extras.get("master"), req.transaction, []
    if master and tx:
        sup = _find_supplier(master, tx)
        exs = [(d, document.extract(d)) for d in req.documents]
        if sup:
            out += _supplier_checks(master, sup, tx, exs)
        out += _doc_vs_request(tx, exs)
        out += _po_check(master, tx, exs)
        out += _duplicates(master, tx, exs)
    sev = {"low": 15, "med": 40, "high": 70, "critical": 95}
    return ModuleResult(module=MODULE, findings=out, latency_ms=(time.perf_counter() - t0) * 1000,
                        score=min(max((sev[f.severity] * f.confidence for f in out), default=0), 100))


def _well_formed_rib(s: str | None) -> bool:
    return bool(re.fullmatch(r"\d{20}", _rib_of(s)))


def _well_formed_iban(s: str | None) -> bool:
    return bool(re.fullmatch(r"TN\d{22}", re.sub(r"[^A-Za-z\d]", "", s or "").upper()))


def _supplier_checks(master, sup, tx, exs) -> list[Finding]:
    out, m_rib, seen = [], _rib_of(sup["rib"]), set()
    cands, unconfirmed, confirmed = [], set(), set()
    # The TRANSACTION's payee account is always compared with the master. A value that is not RIB/IBAN-shaped cannot be
    # compared (the digits are not an account): DOC_RIB_MALFORMED (REVIEW; a REVIEW token needs a human signature).
    # Skipped when a document already reported the same malformed run.
    doc_bad = {_digits(r) for _, ex in exs for r in ex.malformed}
    for src, raw, ok, rib in (
            ("transaction.beneficiary_rib", tx.beneficiary_rib, _well_formed_rib(tx.beneficiary_rib), _rib_of(tx.beneficiary_rib)),
            ("transaction.beneficiary_iban", tx.beneficiary_iban, _well_formed_iban(tx.beneficiary_iban),
             _rib_of(tx.beneficiary_iban, True))):
        if not raw:
            continue
        if ok:
            cands.append((src, raw, rib))
        elif _digits(raw) not in doc_bad:
            out.append(_f("DOC_RIB_MALFORMED", "med", 0.9, raw, source=src, supplier_id=sup["supplier_id"]))
    # Documents: only well-formed candidates (document.py puts everything else in ex.malformed, never here).
    for d, ex in exs:
        cands += [(f"doc:{d.doc_id}.rib", c.raw, _rib_of(c.raw)) for c in ex.ribs]  # every RIB in the doc
        cands += [(f"doc:{d.doc_id}.iban", c.raw, _rib_of(c.raw, True)) for c in ex.ibans]
        # Unlabelled AND no banking word within NEAR chars: kept only because the key validates (~1 in 97 random
        # 20-digit references). A mismatch there is not proof of a payee swap -> UNCONFIRMED (REVIEW-level), not a hard block.
        unconfirmed |= {_rib_of(c.raw, i) for i, cs in ((False, ex.ribs), (True, ex.ibans)) for c in cs
                        if not c.labelled and not c.near_bank}
        confirmed |= {_rib_of(c.raw, i) for i, cs in ((False, ex.ribs), (True, ex.ibans)) for c in cs
                      if c.labelled or c.near_bank}
    for src, raw, rib in cands:
        if not raw or not rib or rib == m_rib or rib in seen:
            continue
        seen.add(rib)
        if not _verified_change(master, sup["supplier_id"], rib):
            pending = any(c["supplier_id"] == sup["supplier_id"] and _rib_of(c["new_rib"]) == rib
                          for c in master.get("change_requests", []))
            soft = rib in unconfirmed and rib not in confirmed and src.startswith("doc:") and not any(
                s2.startswith("transaction.") and r2 == rib for s2, _, r2 in cands)  # tx account: always a hard block
            if soft:
                out.append(_f("XV_RIB_MISMATCH_UNCONFIRMED", "med", 1.0, raw, source=src,
                              supplier_id=sup["supplier_id"], unverified_change_request_exists=pending))
            else:
                out.append(_f("XV_RIB_MISMATCH_SUPPLIER_MASTER", "critical", 0.95, raw, source=src,
                              supplier_id=sup["supplier_id"], verified_change_request=False,
                              unverified_change_request_exists=pending))
    if tx.beneficiary_name and _names_differ(tx.beneficiary_name, sup["name"]):
        out.append(_f("XV_BENEFICIARY_NAME_MISMATCH", "med", 0.75, tx.beneficiary_name,
                      master_name=sup["name"]))
    for d, ex in exs:
        if ex.supplier_name and _names_differ(ex.supplier_name, sup["name"]):
            out.append(_f("XV_BENEFICIARY_NAME_MISMATCH", "med", 0.75, ex.supplier_name,
                          master_name=sup["name"], doc_id=d.doc_id))
        if ex.mf and sup.get("matricule_fiscal") and _mf(ex.mf) != _mf(sup["matricule_fiscal"]):
            out.append(_f("XV_MF_MISMATCH", "med", 0.8, ex.mf, master_mf=sup["matricule_fiscal"],
                          doc_id=d.doc_id))
    return out


def _doc_vs_request(tx, exs) -> list[Finding]:
    return [_f("XV_AMOUNT_DOC_VS_REQUEST", "high", 0.9, ex.raw["ttc"], doc_id=d.doc_id,
               doc_ttc=str(ex.ttc), request_amount=str(tx.amount_tnd))
            for d, ex in exs if ex.ttc is not None and abs(ex.ttc - tx.amount_tnd) > AMOUNT_TOL]


# Statuses meaning "nothing left to pay on this PO". Anything else (open, partial, unknown) is not flagged here.
PO_NOT_OPEN = {"closed", "cancelled", "canceled", "paid", "fully_paid", "settled", "invoiced", "fully_invoiced", "completed"}


def _po_check(master, tx, exs) -> list[Finding]:
    po = next((p for p in master.get("purchase_orders", []) if tx.po_ref and p["po_ref"] == tx.po_ref), None)
    if not po:
        return []
    out = []
    status = re.sub(r"[\s-]+", "_", str(po.get("status") or "").strip().lower())
    if status in PO_NOT_OPEN:  # paying against a PO that is closed / cancelled / already fully paid
        out.append(_f("XV_PO_NOT_OPEN", "high", 0.85, f"purchase_orders.{po['po_ref']}.status='{po.get('status')}'",
                      po_ref=po["po_ref"], status=str(po.get("status"))))
    po_amt = Decimal(str(po["amount_tnd"]))
    ttc = next((ex.ttc for _, ex in exs if ex.ttc is not None), None)
    amt = ttc if ttc is not None else tx.amount_tnd
    if amt > po_amt * (1 + PO_OVERRUN) + AMOUNT_TOL:
        ev = next((ex.raw["ttc"] for _, ex in exs if ex.ttc is not None), f"transaction.amount_tnd={tx.amount_tnd}")
        out.append(_f("XV_AMOUNT_VS_PO", "high", 0.85, ev, po_ref=po["po_ref"], po_amount=str(po_amt), amount=str(amt)))
    return out


def _duplicates(master, tx, exs) -> list[Finding]:
    """Invoice number already attached to a *different* payment in history (re-processing the same tx is not a duplicate)."""
    paid = {(h.get("invoice_ref") or "").upper() for h in master.get("tx_history", []) if h.get("id") != tx.id}
    return [_f("XV_DUPLICATE_INVOICE_NUMBER", "high", 0.9, ex.invoice_no, doc_id=d.doc_id)
            for d, ex in exs if ex.invoice_no and ex.invoice_no.upper() in paid]
