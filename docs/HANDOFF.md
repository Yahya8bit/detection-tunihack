# Handoff
Cross-lane change requests go here.

## Lane A -> all lanes (contracts of the core)
- Detectors get `ctx.extras["session"]` (SQLAlchemy Session on the store: models in `tunance.store.models`) when run through
  `server/service.py`; it may be absent in unit tests -> fall back to `tests/fixtures/master_small.json`.
- `ModuleResult.hard_block=True` forces BLOCK. LLM-sourced findings MUST set `meta={"llm": True}` (or module name ending `_llm`):
  weight is capped at `llm_weight_cap` and they can only add risk.
- A finding for a *verified* RIB change must NOT be emitted as XV_RIB_MISMATCH...; if emitted, set `meta["verified_change_request"]=True` to skip the hard block.
- `engine.decision.assess(req, ctx)` = sequential offline path; `decide(req, results, ctx)` = pure aggregation (lane C's graph should call `decide`).
  server/service.py uses `tunance.agents.graph.assess(req, ctx)` if that module exists, else the sequential path.
- Env: `TUNANCE_TOKEN_SECRET`, `TUNANCE_REVIEWER_KEY` (required, fail-closed), `TUNANCE_DB` (default sqlite:///tunance.db),
  `TUNANCE_SANDBOX_UNGUARDED=1` enables gateway `/unguarded/execute_transfer` (victim_agent unprotected mode only).
- Gateway app: `gateway.payments_gateway:app` (POST /execute_transfer, /unguarded/execute_transfer, GET /transfers).
  MCP: `make mcp` (stdio) / `make mcp MCP_ARGS=--http`. API: `tunance.server.api:app` POST /assess.
- Deps added to pyproject on main: sqlalchemy, fastapi, uvicorn, mcp<2 (v2 renamed FastMCP).
- Lane B worktree branched before engine landed: `git merge main` into lane-B when convenient.

## Lane B → human (deps, conventions)
- **Deps needed in pyproject (not committed by lane B):** `pymupdf` (AGPL — flag in ETHICS_SCOPE/pitch), `rapidfuzz`, `scikit-learn`, `joblib` (numpy/pandas come with sklearn/needed for B3). PDF tests use `importorskip`; text-only paths work without pymupdf. Tested locally via `uv pip install` (not `uv add`).
- **Shared working tree warning:** lanes A/B were editing the same checkout/branch (a lane-A deps commit landed on `lane-B`). Lane B now works in its own worktree `../astrafenix-B` on branch `lane-B`.
- **document.extract(doc) -> Extracted** is public; `consistency.py` reuses it (fields: invoice_no, date, mf, rib, iban, ht, tva_lines, ttc, raw{} literal evidence strings).
- **Master data for detectors:** `ctx.extras["master"]` = dict with the `tests/fixtures/master_small.json` shape (users, suppliers, purchase_orders, tx_history, approvals, change_requests). Lane A: fill it from the store when building Context.
- **B3 transaction / ablation (for lane D eval):** `from tunance.modules.transaction import score_variant`; `score_variant("mad"|"isoforest"|"gbm")` returns an object with `.run(req, ctx) -> ModuleResult` and `.score(req, ctx) -> float` (raw anomaly score, higher = more anomalous, use for PR-AUC). Learned arms replace ONLY the amount-anomaly finding (emitted as `TX_AMOUNT_OUTLIER_USER`, `meta.variant`); dup/structuring/new-beneficiary/burst/off-hours rules are shared. Models load from `models/transaction_<name>.joblib` (or `ctx.extras["tx_models"]`). Please gitignore `models/*.joblib` (or decide to commit).
- **Dev schema `scripts/fit_transaction.py` expects (lane D):** `data/splits/dev_*.jsonl` lines `{"request": <AssessmentRequest JSON>, "label": "legit"|"attack", "family": "A".."I"|null}`; master from `data/generated/master.json`. `python scripts/fit_transaction.py` (refuses any `test_*` file). GBM positives = families `--positive-families` (default B,G,I); if dev has none, only isoforest is fitted. Needs requests whose `transaction.id` is unique and NOT in master `tx_history` (history is point-in-time, same id excluded).
- **Master history extras:** `tx_history[].invoice_ref` (optional) enables duplicate-by-invoice detection (TX_DUPLICATE, XV_DUPLICATE_INVOICE_NUMBER). Approvals are looked up by `tx_id` == tx.id / invoice_ref / po_ref.
