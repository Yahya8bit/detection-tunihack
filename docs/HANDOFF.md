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
