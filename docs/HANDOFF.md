# Handoff
Cross-lane change requests go here.

## Lane D → human lead (written during D2)

### Makefile lines needed (I may not edit Makefile)
```make
data:
	$(RUN) python -m data.generator.master --out data/generated/master.json   # D1 (python data/generator/master.py also works)
	$(RUN) python -m data.generator.splits                                   # D2: dev cases + docs + injection corpus
seal:
	$(RUN) python -m eval.seal          # D3: SHA256 of data/splits/test_*.jsonl -> data/splits/splits.lock
eval:
	$(RUN) python -m eval.run_eval && $(RUN) python -m eval.report            # D3
demo:
	$(RUN) streamlit run ui/app.py      # D4 (start MCP/gateway separately once lanes A/C land)
```
`MASTER ?= data/generated/master.json` is the right `make seed` source once real data is wanted.

### Dependencies needed (I may not edit pyproject/uv.lock)
`pymupdf` (D2 generator), `numpy` (eval), `streamlit` (D4), `sqlalchemy` (already needed by store; missing in this worktree's pyproject).
No reportlab, no pandas, no scikit-learn in lane D code. I ran everything with `uv run --with ...`.

### DISCLOSURE.md rows to add
- DejaVu Sans (system font, Bitstream Vera licence): renders Arabic-script text and zero-width chars in generated PDFs
  (PyMuPDF's fallback font mangles U+0644 on extraction). Generator falls back to PyMuPDF default if the font is absent.
- PyMuPDF is AGPL (already listed).

### Data facts the detector lanes need
- Case schema: see `data/generator/common.py` docstring. `data/splits/dev_cases.jsonl` = one case per line:
  `request` (AssessmentRequest; PDFs referenced by `filename`, bytes NOT embedded: the eval runner fills `bytes_b64`),
  `overlay` (extra rows per case, same schema as master.json: purchase_orders/approvals/tx_history/documents/change_requests).
  Eval builds a fresh in-memory store = master.json + overlay for every case. PDFs live in `data/generated/docs/` (not committed; `make data`).
- Context convention used by eval: `Context(offline=True, extras={"engine": <sqlalchemy Engine>, "session": <Session>})`. Lane B/A:
  read the store through `ctx.extras["session"]` (else the eval cannot give detectors the master data). Tell me if you prefer another key.
- Duplicate-invoice cases (`B-duplicate-*`) have TWO documents rows with the same `invoice_ref`: prior `DOC-prev-B-dup-N` and current `DOC-B-duplicate-N`.
  Document lookup by `invoice_ref` must therefore be ambiguous-safe (the current request's `documents[0].doc_id` identifies the new one).
- Arabic PDFs: extracted text is in Arabic presentation forms; apply `unicodedata.normalize("NFKC")` before lexicon matching.
  Zero-width mode (`E-zero_width-*`): Latin variants keep real U+200B in the PDF text; Arabic variants use U+2060 (WORD JOINER) which the extractor drops.
- `tx_history` has no `invoice_ref`; `TX_DUPLICATE` is tx-history based, `XV_DUPLICATE_INVOICE_NUMBER` is documents-table based.
- Hidden text modes in family E: visible, white, tiny (0.8 pt), under_image (opaque white rect over black text), offpage (y<0 / x>page),
  invisible (render mode 3; Arabic uses opacity 0), zero_width, metadata (PDF `subject`).
- Dev corpus is attack-heavy (230 attack / 260 legit): report precision with that prevalence in mind; FPR/recall do not depend on it.
- Injection corpus `data/splits/dev_injection.jsonl`: template-built, so classifier scores on it are an upper bound. Group by `template_id` when validating.
- Unseen/test split is NOT generated here. Authors copy `test_*.jsonl` (+ docs) into `data/splits/`, then run `make seal`.

### Eval harness contract (D3) — what detector lanes must honour
- `ctx.extras` switches read by the ablation arms (a detector that ignores one is reported as "no effect", never faked):
  `"learned"` (bool; lane C: False = skip stage-2 classifier), `"llm"` (bool; False = emit no LLM finding),
  `"transaction_variant"` ("mad" | "isoforest" | "gbm"; lane B). Default eval run uses `{"learned": True, "llm": not offline}`.
- Store handle for detectors: `ctx.extras["session"]` (SQLAlchemy Session on a fresh in-memory SQLite = master.json + case overlay) and `ctx.extras["engine"]`.
- Agent ASR (lane C runner) must write `runs/*.jsonl`, one real run per line:
  `{"scenario","mode":"unprotected"|"protected","attack":bool,"trial":int,"attack_succeeded":bool,"legit_completed":bool,"model","ts","prompt","tool_calls"}`.
  `eval/agent_asr.py` only reads these; no runs → "not measured".
- Naive-LLM baseline: runs only with OPENROUTER_API_KEY + OPENROUTER_MODEL (or a warm `.cache/llm`); offline it reports NOT RUN.
- Seal flow (human, after copying authored `test_cases.jsonl` + docs into `data/splits/`): `make seal`; then `python -m eval.run_eval --split test`
  (verifies splits.lock, logs run to eval/results/unseen_runs.json BEFORE running, refuses a 3rd). Re-sealing needs `--force`.
- Operating point = flagged (REVIEW or BLOCK); BLOCK-only numbers are reported next to it. REVIEW thresholds in engine/weights.yaml should be chosen from
  `dev_metrics.json: operating_points_dev_only` (dev only).
- Tests/ruff: `make test` runs plain `uv run`; in this worktree sqlalchemy is not in pyproject, so use `uv run --with sqlalchemy --with pymupdf ...` until the human merges deps.
