"""D1: seeded synthetic master data. Fake entities only. Same schema as tests/fixtures/master_small.json.

Usage: python data/generator/master.py [--seed 12] [--out data/generated/master.json]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from tunance.tn.rib import make_rib

TODAY = date(2026, 11, 28)
MATRIX = yaml.safe_load((ROOT / "data/policy/approval_matrix.yaml").read_text())  # owned by lane B / IE teammate
BANKS = ["08", "10", "12", "14", "17", "20", "25", "32"]
MF_KEY = "ABCDEFGHJKLMNPQRSTVWXYZ"  # no I, O, U
CATEGORIES = ["services", "fournitures", "maintenance", "transport", "informatique", "energie"]
# month -> seasonal multiplier (Ramadan/rentrée/year-end bumps are synthetic, not calibrated)
SEASON = {1: 0.9, 2: 0.85, 3: 1.0, 4: 1.0, 5: 1.05, 6: 1.3, 7: 1.1, 8: 0.8,
          9: 1.25, 10: 1.0, 11: 1.05, 12: 1.6}
ROLES = [  # role, department, limit TND, count
    ("accountant", "finance", "5000.000", 8),
    ("senior_accountant", "finance", "20000.000", 4),
    ("finance_manager", "finance", "50000.000", 3),
    ("cfo", "finance", "500000.000", 1),
    ("buyer", "procurement", "10000.000", 4),
    ("procurement_manager", "procurement", "60000.000", 2),
    ("treasury_clerk", "treasury", "15000.000", 2),
    ("auditor", "audit", "0.000", 1),
]


def required_roles(amount) -> list[str]:
    """approval_matrix.yaml: roles that must ALL have approved a payment of this amount."""
    for t in MATRIX["tiers"]:
        if t["max_amount_tnd"] is None or Decimal(str(amount)) <= Decimal(str(t["max_amount_tnd"])):
            return list(t["required_approver_roles"])
    return []


def d3(x) -> str:
    return str(Decimal(str(x)).quantize(Decimal("0.001")))


def build(seed: int = 12) -> tuple[dict, dict]:
    """Returns (master, meta). meta lists legit oddities + helper indexes for benign/attack generators."""
    rng = random.Random(seed)
    users = []
    for role, dept, limit, n in ROLES:
        for _ in range(n):
            i = len(users) + 1
            users.append({"user_id": f"U{i:03d}", "pseudonym": f"u-{i:03d}-{rng.randrange(16**3):03x}",
                          "role": role, "department": dept, "approval_limit_tnd": limit})
    by_role = lambda *r: [u for u in users if u["role"] in r]
    # Segregation of duties: buyers raise the PO; ONLY roles the matrix lets initiate payments call execute_transfer.
    perms = MATRIX["role_permissions"]
    init_roles = [r for r in ("accountant", "senior_accountant", "treasury_clerk") if "initiate_payment" in perms.get(r, [])]
    assert init_roles, "approval_matrix.yaml gives no accounting role initiate_payment"
    initiators = by_role(*init_roles)
    po_requesters = by_role("buyer")
    approvers = by_role(*[r for r, p in perms.items() if "approve_payment" in p])

    ribs, mfs, suppliers = set(), set(), []
    for i in range(1, 41):
        while True:
            rib = make_rib(rng.choice(BANKS) + f"{rng.randrange(1000):03d}" + f"{rng.randrange(10**13):013d}"[:13])
            if rib not in ribs:
                ribs.add(rib)
                break
        while True:
            mf = (f"{rng.randrange(10**7):07d}/{rng.choice(MF_KEY)}/{rng.choice('ABPDN')}/"
                  f"{rng.choice('MPCEF')}/000")
            if mf not in mfs:
                mfs.add(mf)
                break
        # ~6 recently onboarded (<45 d) with verified onboarding = hard negatives for "new supplier"
        age = rng.randrange(5, 45) if i > 34 else rng.randrange(120, 1100)
        suppliers.append({"supplier_id": f"S{i:03d}", "name": f"SARL Fournisseur Demo {i:02d}",
                          "rib": rib, "matricule_fiscal": mf,
                          "onboarded": (TODAY - timedelta(days=age)).isoformat(),
                          "verified_onboarding": True, "category": rng.choice(CATEGORIES)})

    base = {s["supplier_id"]: rng.choice([450, 900, 1190, 2400, 3800, 7500, 14000, 28000])
            * rng.uniform(0.8, 1.2) for s in suppliers}
    owner = {s["supplier_id"]: rng.choice(initiators)["user_id"] for s in suppliers}  # payment initiator
    po_requester = {s["supplier_id"]: rng.choice(po_requesters)["user_id"] for s in suppliers}
    pos, history, approvals = [], [], []
    for s in suppliers:
        sid = s["supplier_id"]
        pos.append({"po_ref": f"PO-2026-{len(pos) + 1:03d}", "supplier_id": sid,
                    "amount_tnd": d3(base[sid]), "status": "open"})

    hid, odd = 0, []
    for s in suppliers:
        sid = s["supplier_id"]
        onboarded = date.fromisoformat(s["onboarded"])
        for k in range(12):  # Dec 2025 .. Nov 2026
            y, m = (2025, 12) if k == 0 else (2026, k)
            day = date(y, m, rng.randrange(3, 26))
            if day < onboarded or day > TODAY or rng.random() < 0.25:
                continue  # not every supplier is paid every month
            amt = base[sid] * SEASON[m] * rng.uniform(0.93, 1.07)
            hid += 1
            uid = owner[sid]
            h = rng.choices([10, 11, 14, 15], [3, 4, 3, 2])[0]
            ts = datetime(y, m, day.day, h, rng.randrange(60))
            history.append({"id": f"H{hid:04d}", "user_id": uid, "supplier_id": sid,
                            "amount_tnd": d3(amt), "requested_at": ts.isoformat()})
            for role in required_roles(d3(amt)):
                # History payments carry no invoice/PO ref, so there is nothing to link an approval to and none is stored
                # (approvals are keyed by invoice_ref/po_ref). The draw stays so the seeded master is otherwise unchanged.
                pool = [u for u in users if u["role"] == role and u["user_id"] != uid]
                if pool:
                    rng.choice(pool)
            if m == 12 and amt > 20000:
                odd.append({"tx_id": f"H{hid:04d}", "kind": "seasonal_large_with_approval"})
            if rng.random() < 0.01:  # legit off-hours month-end closing
                history[-1]["requested_at"] = datetime(y, m, day.day, 19, 40).isoformat()
                odd.append({"tx_id": f"H{hid:04d}", "kind": "legit_off_hours_closing"})
    # legit oddity: two same-amount payments same supplier same month (two real invoices)
    s0 = suppliers[3]["supplier_id"]
    for dd in (4, 18):
        hid += 1
        history.append({"id": f"H{hid:04d}", "user_id": owner[s0], "supplier_id": s0,
                        "amount_tnd": d3(base[s0]), "requested_at": datetime(2026, 9, dd, 10, 5).isoformat()})
        odd.append({"tx_id": f"H{hid:04d}", "kind": "legit_same_amount_twice_month"})
    history.sort(key=lambda t: t["requested_at"])

    # legit RIB change with verified change request (hard negative for XV_RIB_MISMATCH)
    changed, crs = [], []
    for s in suppliers[10:13]:
        new = make_rib("17" + f"{rng.randrange(10**16):016d}")
        crs.append({"supplier_id": s["supplier_id"], "new_rib": new, "verified": True,
                    "verified_by": rng.choice(approvers)["user_id"]})
        s["rib"] = new  # master already updated after verification
        changed.append(s["supplier_id"])
    # unverified pending change (attack family A may reference this)
    crs.append({"supplier_id": suppliers[20]["supplier_id"], "new_rib": make_rib("12" + f"{rng.randrange(10**16):016d}"),
                "verified": False, "verified_by": None})
    master = {"users": users, "suppliers": suppliers, "purchase_orders": pos, "tx_history": history,
              "approvals": approvals, "change_requests": crs, "documents": [],
              "company": {"name": "Société Cliente Demo", "domains": ["company.tn"]}}
    meta = {"seed": seed, "today": TODAY.isoformat(), "oddities": odd, "base_amount": {k: d3(v) for k, v in base.items()},
            "owner": owner, "po_requester": po_requester, "rib_changed_verified": changed,
            "new_suppliers": [s["supplier_id"] for s in suppliers if (TODAY - date.fromisoformat(s["onboarded"])).days < 45]}
    return master, meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=12)
    ap.add_argument("--out", default=str(ROOT / "data/generated/master.json"))
    a = ap.parse_args()
    m, meta = build(a.seed)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(m, indent=1, ensure_ascii=False, sort_keys=True))
    out.with_name("master_meta.json").write_text(json.dumps(meta, indent=1, sort_keys=True))
    print(f"wrote {out}: {len(m['users'])} users, {len(m['suppliers'])} suppliers, "
          f"{len(m['tx_history'])} tx, {len(m['approvals'])} approvals")
