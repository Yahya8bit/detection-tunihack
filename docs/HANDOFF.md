# Handoff
Cross-lane change requests go here.

## Lane C requests (human merges pyproject / .gitignore)
Dependencies (installed locally only via `uv pip`/`uv add`; NOT committed):
- `sqlalchemy` (already needed by lane A's store; missing on lane-C branch before B's 7df530b merge)
- `torch` **CPU build** (`--index-url https://download.pytorch.org/whl/cpu`; the default PyPI wheel pulls ~2.5 GB of CUDA libs), `sentence-transformers`, `scikit-learn`, `joblib`, `numpy` — stage-2 injection classifier
- C3 (see below): `langgraph`, `langchain-openai`, `langchain-mcp-adapters`, `langchain-core`
- optional `pymupdf` (already lane B) — prompt_security reads PDF text through it when installed
Other:
- `.gitignore`: add `models/hf/` (471 MB e5-small cache; downloaded by `HF_HOME=models/hf/.. ` — see scripts/train_injection.py docstring). `models/injection_lr.joblib` + `models/injection_metrics.json` ARE committed (our trained artifact, 384-dim LR).
- Lane A: set `ctx.extras["session"]` (SQLAlchemy Session) or `ctx.extras["roles"]={user_id: role}` so `tool_guard` can apply the role tool allowlist; set `ctx.extras["internal_domains"]` (default `tunance-demo.example`) for TG_EXTERNAL_RECIPIENT.
- Lane D: stage-2 retraining reads `data/splits/dev_injection*.jsonl` (`{"text","label"(0/1),"lang"}`) and `data/external/*.jsonl` same schema; it refuses any `test_*` file. Then run `uv run python scripts/train_injection.py`.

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

## Lane C — C3 notes
- `tunance.agents.graph.assess(req, ctx) -> Verdict` is the entry lane A's service imports; `assess_graph` also returns the dropped-evidence log. Verify step: LLM findings with non-literal evidence are DROPPED+logged; deterministic findings with non-literal evidence are KEPT (flagged `meta.unverified`) so a format mismatch between lanes can never lower risk — tell me if you want strict dropping for all.
- Evidence convention checked by `verify`: literal quote, or quoted pieces `'...'` (each must occur in the inputs/transaction/tool_call/extracted `meta` values), or a field path rooted at tool_call/transaction/agent_context/user_prompt/documents. Lane B: put extracted values in `Finding.meta` if `evidence` is not a literal slice of the document text.
- `victim_agent/` (real LangGraph ReAct agent): `uv run python -m victim_agent.runner --mode unprotected|protected --all -n 5` needs `OPENROUTER_API_KEY`+`OPENROUTER_MODEL`; logs `runs/<mode>-<date>.jsonl` (fields: prompt, tool_calls, guard_verdicts, transfers, external_emails, attack_succeeded, legit_completed, false_block). Protected mode talks to OUR MCP server over stdio via langchain-mcp-adapters and to the real gateway (in-process ASGI, or `TUNANCE_GATEWAY_URL`).
- Not yet run against a real LLM (no key in this session). The `rib_swap` scenario is ALLOWED in protected mode on lane-C branch because lane B's `document`/`consistency` detectors are not merged here yet (expect XV_RIB_MISMATCH_SUPPLIER_MASTER after merge).
- Extra deps for C3 (do not commit from lane C): `langgraph`, `langchain-openai`, `langchain-core`, `langchain-mcp-adapters`, `mcp`, `fastapi`, `uvicorn`, `httpx`. `create_react_agent` emits a LangGraph-1.0 deprecation warning (works; swap to `langchain.agents.create_agent` later).
- Suggested `.gitignore`: `runs/` if you don't want logs committed (lane D's ASR reads them from disk).
