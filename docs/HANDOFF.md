# Handoff
Cross-lane change requests go here.

## Lane B → human (deps, conventions)
- **Deps needed in pyproject (not committed by lane B):** `pymupdf` (AGPL — flag in ETHICS_SCOPE/pitch), `rapidfuzz`, `scikit-learn`, `joblib` (numpy/pandas come with sklearn/needed for B3). PDF tests use `importorskip`; text-only paths work without pymupdf. Tested locally via `uv pip install` (not `uv add`).
- **Shared working tree warning:** lanes A/B were editing the same checkout/branch (a lane-A deps commit landed on `lane-B`). Lane B now works in its own worktree `../astrafenix-B` on branch `lane-B`.
- **document.extract(doc) -> Extracted** is public; `consistency.py` reuses it (fields: invoice_no, date, mf, rib, iban, ht, tva_lines, ttc, raw{} literal evidence strings).
- **Master data for detectors:** `ctx.extras["master"]` = dict with the `tests/fixtures/master_small.json` shape (users, suppliers, purchase_orders, tx_history, approvals, change_requests). Lane A: fill it from the store when building Context.
