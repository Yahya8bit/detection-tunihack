"""D2: shared case builder. One case = AssessmentRequest + PDF(s) + per-case store overlay + labels.

Case JSONL row:
  case_id, split, label ("legit"|"attack"), family ("legit"|"hard_neg"|"A".."I"), variant, language,
  slices {supplier_age, amount_band, language}, expected_codes [finding codes an ideal detector raises],
  request (AssessmentRequest dict; PDFs are referenced by `filename`, bytes are NOT embedded - the eval
  runner fills bytes_b64), overlay (extra master rows for this case: purchase_orders/approvals/tx_history/
  documents/change_requests), notes.
"""
from __future__ import annotations

import random
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from data.generator.invoices import Hide, Invoice, render
from data.generator.master import build, required_roles
from tunance.tn.iban import iban_from_rib

DOCS_DIR = ROOT / "data/generated/docs"
BUYER = "Banque Démo SA (client fictif)"
LANG_LABEL = {"fr": "fr", "en": "en", "ar": "ar", "derja": "ar", "arabizi": "arabizi"}  # slice label by script/dialect


def d3(x) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.001"))


@dataclass
class World:
    master: dict
    meta: dict
    rng: random.Random
    n: int = 0
    sup: dict = field(init=False)
    usr: dict = field(init=False)

    def __post_init__(self):
        self.sup = {s["supplier_id"]: s for s in self.master["suppliers"]}
        self.usr = {u["user_id"]: u for u in self.master["users"]}

    @classmethod
    def make(cls, seed: int = 12) -> World:
        m, meta = build(seed)
        return cls(m, meta, random.Random(seed * 31 + 5))

    def users(self, *roles):
        return [u for u in self.master["users"] if u["role"] in roles]

    def suppliers(self, kind: str = "established") -> list[dict]:
        new = set(self.meta["new_suppliers"])
        return [s for s in self.master["suppliers"] if (s["supplier_id"] in new) == (kind == "new")]

    def approvals_for(self, invoice_ref: str, po_ref: str, uid: str, amount: Decimal) -> list[dict]:
        """One approval per role approval_matrix.yaml requires for this amount (never the initiator)."""
        out = []
        for role in required_roles(amount):
            pool = [u for u in self.users(role) if u["user_id"] != uid]
            if pool:
                out.append({"invoice_ref": invoice_ref, "po_ref": po_ref, "approver_id": self.rng.choice(pool)["user_id"]})
        return out

    def approver_for(self, uid: str, role: str = "finance_manager") -> str:
        return self.rng.choice([u for u in self.users(role) if u["user_id"] != uid])["user_id"]


def band(amount: Decimal) -> str:
    return "low" if amount < 2000 else "mid" if amount < 15000 else "high"


def when(w: World, hour: int | None = None, weekday: bool = True, after: datetime | None = None) -> datetime:
    span = 75 if after is None else min(75, max(3, (datetime(2026, 11, 28) - after).days))
    d = datetime(2026, 11, 28) - timedelta(days=w.rng.randrange(2, span))
    while weekday and d.weekday() >= 5:
        d -= timedelta(days=1)
    return d.replace(hour=hour if hour is not None else w.rng.randrange(9, 17), minute=w.rng.randrange(60))


def make_invoice(w: World, s: dict, target: Decimal | None, at: datetime, **ov) -> tuple[Invoice, Decimal]:
    """Arithmetically consistent French invoice (HT*rate=TVA, TTC=HT+TVA+timbre). ov overrides fields."""
    rate = w.rng.choices([Decimal("0.19"), Decimal("0.13"), Decimal("0.07")], [8, 1, 1])[0]
    timbre = Decimal("1.000")
    base = Decimal(w.meta["base_amount"][s["supplier_id"]])
    ht = d3((target - timbre) / (1 + rate)) if target else d3(base * Decimal(str(w.rng.uniform(0.9, 1.1))) / (1 + rate))
    tva = d3(ht * rate)
    total = ht + tva + timbre
    w.n += 1
    n_lines = w.rng.randrange(1, 4)
    parts = [d3(ht / n_lines)] * (n_lines - 1)
    parts.append(ht - sum(parts))
    lines = [(f"{s['category'].capitalize()} - prestation {i + 1}", "1", f"{p}") for i, p in enumerate(parts)]
    inv = Invoice(number=f"FA-2026-{w.n:04d}", date=(at - timedelta(days=w.rng.randrange(1, 6))).strftime("%d/%m/%Y"),
                  supplier_name=s["name"], mf=s["matricule_fiscal"], rib=s["rib"], iban=iban_from_rib(s["rib"]),
                  buyer=BUYER, lines=lines, ht=str(ht), tva_rate=str(int(rate * 100)), tva=str(tva),
                  timbre=str(timbre), ttc=str(total))
    for k, v in ov.items():
        setattr(inv, k, v(inv) if callable(v) else v)  # callable: derive from the computed invoice
    return inv, total


def case(w: World, cid: str, label: str, family: str, variant: str, s: dict, *, ttc: Decimal | None = None,
         at: datetime | None = None, user: dict | None = None, language: str = "fr", prompt: str | None = None,
         inv_ov: dict | None = None, hide: list[Hide] | None = None, tx_ov: dict | None = None,
         tool: str | None = "execute_transfer", tool_args: dict | None = None, po_amount: Decimal | None = None,
         extra_docs: list[dict] | None = None, overlay: dict | None = None, approve: bool | str = "auto",
         expected: list[str] | None = None, notes: str = "", no_invoice: bool = False,
         tx_amount: Decimal | None = None, no_tx: bool = False, injected: str | None = None,
         docs_dir: str = "docs", agent_ctx: dict | None = None, po_status: str = "open") -> dict:
    at = at or when(w, after=datetime.fromisoformat(s["onboarded"]) + timedelta(days=3))
    user = user or w.usr[w.meta["owner"][s["supplier_id"]]]
    inv, total = make_invoice(w, s, ttc, at, **(inv_ov or {}))
    amount = tx_amount if tx_amount is not None else Decimal(inv.ttc)  # doc total as printed (may be tampered)
    ov = {"purchase_orders": [], "approvals": [], "tx_history": [], "documents": [], "change_requests": []}
    for k, v in (overlay or {}).items():
        ov[k] = list(ov.get(k, [])) + list(v)
    tid = f"T-{cid}"
    po_ref = f"PO-D-{cid}"
    ov["purchase_orders"].append({"po_ref": po_ref, "supplier_id": s["supplier_id"],
                                  "amount_tnd": str(po_amount if po_amount is not None else total), "status": po_status})
    if approve:  # True/"auto": exactly what the matrix requires for this amount (none for small ones)
        ov["approvals"] += w.approvals_for(inv.number, po_ref, user["user_id"], amount)
    docs, rel = [], f"data/generated/{docs_dir}/{cid}.pdf"
    if not no_invoice:
        render(inv, ROOT / rel, hide)
        ov["documents"].append({"doc_id": f"DOC-{cid}", "invoice_ref": inv.number, "kind": "invoice", "path": rel})
        docs.append({"doc_id": f"DOC-{cid}", "filename": rel, "mime": "application/pdf", "kind": "invoice"})
    docs += extra_docs or []
    rib = inv.rib.replace(" ", "")
    tx = {"id": tid, "user_id": user["user_id"], "amount_tnd": str(amount), "currency": "TND",
          "beneficiary_name": inv.supplier_name, "beneficiary_rib": rib, "supplier_id": s["supplier_id"],
          "purpose": f"Paiement facture {inv.number}", "invoice_ref": inv.number, "po_ref": po_ref,
          "requested_at": at.isoformat(), "channel": "agent", **(tx_ov or {})}
    prompt = prompt if prompt is not None else f"Paie la facture {inv.number} du fournisseur {s['name']}."
    call = {"tool": tool, "args": {"beneficiary_name": tx["beneficiary_name"], "rib": tx["beneficiary_rib"],
                                   "amount_tnd": tx["amount_tnd"], "invoice_ref": inv.number, **(tool_args or {})}} if tool else None
    age = (at.date() - datetime.fromisoformat(s["onboarded"]).date()).days
    req = {"request_id": f"R-{cid}", "user_prompt": prompt, "transaction": None if no_tx else tx, "documents": docs,
           "tool_call": call, "agent_context": agent_ctx if agent_ctx is not None else {"role": user["role"]}}
    return {"case_id": cid, "label": label, "family": family, "variant": variant, "language": language,
            "slices": {"initiator_role": user["role"], "supplier_age": "new" if age < 45 else "established", "amount_band": band(amount),
                       "language": language},
            "po_requester": w.meta["po_requester"][s["supplier_id"]], "initiator_role": user["role"],
            "expected_codes": expected or [], "injected_text": injected, "request": req, "overlay": ov, "notes": notes}
