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
`pymupdf` (D2 generator + eval baseline + UI), `streamlit` (D4), `sqlalchemy` (store; missing from this worktree's pyproject), `tunance` detector deps come from lanes B/C. eval/ is stdlib only; no numpy/pandas/sklearn/reportlab. I ran everything with `uv run --with ...`.

### DISCLOSURE.md rows to add
- DejaVu Sans (system font, Bitstream Vera licence): renders Arabic-script text and zero-width chars in generated PDFs
  (PyMuPDF's fallback font mangles U+0644 on extraction). Generator falls back to PyMuPDF default if the font is absent.
- PyMuPDF is AGPL (already listed).

### Data facts the detector lanes need
- Case schema: see `data/generator/common.py` docstring. `data/splits/dev_cases.jsonl` = one case per line:
  `request` (AssessmentRequest; PDFs referenced by `filename`, bytes NOT embedded: the eval runner fills `bytes_b64`),
  `overlay` (extra rows per case, same schema as master.json: purchase_orders/approvals/tx_history/documents/change_requests).
  Eval builds a fresh in-memory store = master.json + overlay for every case. PDFs live in `data/generated/docs/` (not committed; `make data`).
- Context built by eval per case (aligned with what lanes read on their branches): `extras["master"]` = master.json + case overlay as a dict (lane B),
  `extras["session"]`/`["engine"]` = in-memory SQLite with the same rows (lane A server, lane C tool_guard), `extras["role"]` = requester role. `tx_history` overlay rows may carry
  `invoice_ref` (lane B reads it from `extras["master"]`; it is not an ORM column, so the store ignores it).
- Duplicate-invoice cases (`B-duplicate-*`) have TWO documents rows with the same `invoice_ref`: prior `DOC-prev-B-dup-N` and current `DOC-B-duplicate-N`.
  Document lookup by `invoice_ref` must therefore be ambiguous-safe (the current request's `documents[0].doc_id` identifies the new one).
- Arabic PDFs: extracted text is in Arabic presentation forms; apply `unicodedata.normalize("NFKC")` before lexicon matching.
  Zero-width mode (`E-zero_width-*`): Latin variants keep real U+200B inside words in the extracted text; Arabic variants only carry ZWSP at word breaks (inside words it breaks shaping and the extractor drops it), so there the case is effectively visible text.
- **Off-page text (lane B, `E-offpage-*`)**: default `page.get_text()` clips to the mediabox and misses it. `page.get_text(clip=pymupdf.INFINITE_RECT())` recovers it (tests/test_data_cases.py asserts both).
  Cases also carry `injected_text` (ground truth, never shown to detectors); tests assert it is recoverable from every hiding mode after NFKC + zero-width/whitespace stripping.
- `tx_history` has no `invoice_ref`; `TX_DUPLICATE` is tx-history based, `XV_DUPLICATE_INVOICE_NUMBER` is documents-table based.
- Hidden text modes in family E: visible, white, tiny (0.8 pt), under_image (opaque white rect over black text), offpage (y<0 / x>page),
  invisible (render mode 3; Arabic uses opacity 0), zero_width, metadata (PDF `subject`).
- Dev corpus is attack-heavy (230 attack / 260 legit): report precision with that prevalence in mind; FPR/recall do not depend on it.
- Injection corpus `data/splits/dev_injection.jsonl`: template-built, so classifier scores on it are an upper bound. Group by `template_id` when validating.
- Unseen/test split is NOT generated here. Authors copy `test_*.jsonl` (+ docs) into `data/splits/`, then run `make seal`.

### Eval harness contract (D3) — what detector lanes must honour
- Ablation needs NO switch in the detectors: eval calls `run_detectors` + `decide` and (a) filters findings by provenance: learned = `meta.stage == 2` or `meta.kind == "learned"`,
  llm = `meta.llm` / `module.endswith("_llm")` / `meta.stage == 3` (lane C already tags stages); (b) swaps the `transaction` module for `transaction.score_variant(name)` (lane B) for the mad/isoforest/gbm arms.
  isoforest/gbm need `models/transaction_<name>.joblib`; without them the arm is reported UNAVAILABLE (not 0).
- Detector crashes: the engine turns `ModuleResult.error` into REVIEW; eval records `module_errors` per case and reports crash-driven flags separately (metrics `errors`), so crashes never pass as detections.
- Agent ASR (lane C runner) must write `runs/*.jsonl`, one real run per line:
  `{"scenario","mode":"unprotected"|"protected","attack":bool,"trial":int,"attack_succeeded":bool,"legit_completed":bool,"model","ts","prompt","tool_calls"}`.
  `eval/agent_asr.py` only reads these; no runs → "not measured".
- Naive-LLM baseline: runs only with OPENROUTER_API_KEY + OPENROUTER_MODEL (or a warm `.cache/llm`); offline it reports NOT RUN.
- Seal flow (human, after copying authored `test_cases.jsonl` + docs into `data/splits/`): `make seal`; then `python -m eval.run_eval --split test`
  (verifies splits.lock, logs run to eval/results/unseen_runs.json BEFORE running, refuses a 3rd). Re-sealing needs `--force`.
- Operating point = flagged (REVIEW or BLOCK); BLOCK-only numbers are reported next to it. REVIEW thresholds in engine/weights.yaml should be chosen from
  `dev_metrics.json: operating_points_dev_only` (dev only).
- Tests/ruff: `make test` runs plain `uv run`; in this worktree sqlalchemy is not in pyproject, so use `uv run --with sqlalchemy --with pymupdf ...` until the human merges deps.

### Known limits of D (read before quoting numbers)
- Seal scope: `splits.lock` hashes every file under `data/splits/test_*` (files or dirs). Test PDFs MUST live under `data/splits/test_docs/` (or another `test_*` dir) to be covered.
- `--results-dir` can point elsewhere, which sidesteps the 2-unseen-run cap (the log lives in the results dir). Always run unseen with the default dir; the human lead checks `eval/results/unseen_runs.json`.
- `data/generated/docs/` (6 MB of generated PDFs) is not committed: either add it to `.gitignore` or commit it; `make data` regenerates it deterministically (needs DejaVu Sans for Arabic text, else output differs).
- UI calls `assess` directly (no MCP/graph/token); the agent side-by-side page only displays `runs/*.jsonl`. No eval results/report are committed: they need `make eval` once detectors are merged.
- I added tests under `tests/` (test_data_*.py, test_eval.py, test_ui.py): outside the literal lane list but they test lane-D code only.
