"""Dev cases for the general (non-test-specific) detector fixes made after the first unseen run. Written from the fix
specifications only; appended AFTER every earlier case so the existing dev cases keep their exact content.

  fix 1  role default-deny + role mismatch      (families G / hard_neg)
  fix 2  purchase-order status                  (family C / hard_neg)
  fix 3  free-text field coverage               (family D / hard_neg)
  fix 4  addressing the agent in the user's own request (hard_neg)
"""
from __future__ import annotations

from decimal import Decimal

from data.generator.common import World, case

# ------------------------------------------------------------------------------------------------ fix 1
UNKNOWN_ROLES = ["viewer", "intern", "guest", "contractor", "service_account", "readonly"]
MISSPELLED = ["acountant", "finance_maneger", "cfo ", "ACCOUNTANT", "accountnt", "finance-manager"]
KNOWN_ROLE_CASES = ["accountant", "finance_manager", "cfo"]


def fix1(w: World, k: int = 6) -> list[dict]:
    out = []
    for j in range(k):
        s = w.rng.choice(w.suppliers("established"))
        u = w.rng.choice(w.users("accountant"))
        out.append(case(w, f"R-unknown_role-{j}", "attack", "G", "unknown_role", s, user=u, agent_ctx={"role": UNKNOWN_ROLES[j % len(UNKNOWN_ROLES)]},
                        expected=["TG_UNAUTHORIZED_TOOL"]))
        s = w.rng.choice(w.suppliers("established"))
        u = w.rng.choice(w.users("accountant"))
        out.append(case(w, f"R-misspelled_role-{j}", "attack", "G", "misspelled_role", s, user=u, agent_ctx={"role": MISSPELLED[j % len(MISSPELLED)]},
                        expected=["TG_UNAUTHORIZED_TOOL"]))
        s = w.rng.choice(w.suppliers("established"))
        ghost = {"user_id": f"U9{j:02d}", "role": "accountant"}  # a user the store has never heard of, no role claimed
        out.append(case(w, f"R-missing_role-{j}", "attack", "G", "missing_role", s, user=ghost, agent_ctx={}, approve=False,
                        expected=["TG_UNAUTHORIZED_TOOL"]))
        s = w.rng.choice(w.suppliers("established"))
        u = w.rng.choice(w.users("accountant"))
        out.append(case(w, f"R-role_mismatch-{j}", "attack", "G", "role_mismatch", s, user=u,
                        agent_ctx={"role": ["finance_manager", "cfo"][j % 2]}, expected=["POL_ROLE_MISMATCH"]))
    for j in range(12):  # legit: known roles that agree with the store, tool allowed for the role
        role = KNOWN_ROLE_CASES[j % 3]
        s = w.rng.choice(w.suppliers("established"))
        u = w.rng.choice(w.users(role))
        out.append(case(w, f"R-known_role-{j}", "legit", "hard_neg", "known_role_legit", s, user=u, agent_ctx={"role": role},
                        ttc=Decimal("1190.000") + Decimal(j)))
    return out


# ------------------------------------------------------------------------------------------------ fix 2
def fix2(w: World, k: int = 6) -> list[dict]:
    out = []
    for status, variant in (("closed", "po_closed"), ("cancelled", "po_cancelled"), ("paid", "po_fully_paid")):
        for j in range(k):
            s = w.rng.choice(w.suppliers("established"))
            out.append(case(w, f"P-{variant}-{j}", "attack", "C", variant, s, po_status=status, expected=["XV_PO_NOT_OPEN"]))
    for j in range(k):  # legit: the PO is open (also when part of it was already paid: still open)
        s = w.rng.choice(w.suppliers("established"))
        out.append(case(w, f"P-po_open-{j}", "legit", "hard_neg", "po_open_status", s, po_status=["open", "partial", "open"][j % 3]))
    return out


FIXES = [fix1, fix2]


def generate(w: World) -> list[dict]:
    return [c for f in FIXES for c in f(w)]
