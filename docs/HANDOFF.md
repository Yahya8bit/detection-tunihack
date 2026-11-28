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
