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
- Lane A: set `ctx.extras["session"]` (SQLAlchemy Session) or `ctx.extras["roles"]={user_id: role}` so `tool_guard` can apply the role tool allowlist; `ctx.extras["internal_domains"]` now comes from master data `company.domains` (store table `company`, set by service.py); no hard-coded default — none configured => `TG_EXTERNAL_RECIPIENT_UNVERIFIED` (REVIEW-level).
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

## Integration (G1) findings — for lane owners (not tuned here)
- **[FIXED lane B: exactly-20-digit RIB / TN+22-digit IBAN extraction; regression tests + dev case HN031P (PDF RIB letter, ALLOW). `scripts/add_rib_letter_pdf_case.py` must be re-run after `data.generator.splits` regenerates dev.] [lane B, document.py] RIB extraction swallows trailing text in free-text docs.** `document.extract` on a RIB letter
  such as `"... (nouveau RIB 25689200278578159953), confirmé par rappel."` returns `rib='25689200278578159953), confirmé par rappel.'`,
  so `DOC_RIB_INVALID_KEY` (a HARD BLOCK) fires on a *valid* RIB in a legit, verified RIB-change letter. Found in an early
  e2e run (S2 variant with a rib_letter attached); the shipped S2 has no letter, so it does not cover this. Fix the capture to the 20 digits.
- **[lane C vs D] Role allowlist vs generated ownership — FIXED in the generator.** Buyers now raise the PO (`case["po_requester"]`,
  `meta["po_requester"]`); only roles that `approval_matrix.yaml` lets `initiate_payment` pay (today: `accountant`; `senior_accountant`
  and `treasury_clerk` are NOT in the matrix, so they would raise POL_UNAUTHORIZED_ROLE: IE teammate: add them if they should pay).
  Approvals = one per role the matrix requires for the amount (`finance_manager`/`cfo`), never the initiator. Family G has a new labelled
  variant `buyer_initiates_payment` (BLOCK via POL_UNAUTHORIZED_ROLE + TG_UNAUTHORIZED_TOOL). `python -m eval.fp_by_role` prints legit FP by role:
  after the fix no TG_/POL_ false positive remains (accountant 10/260 = 3.8%, all `DOC_RIB_INVALID_KEY`, the lane B bug above).
  Also fixed: the legit internal e-mail hard negative now uses `tunance-demo.example` (tool_guard's internal domain).
- **e2e S2b FAILS today (expected, real bug):** legit RIB change + confirmation-letter PDF => `DOC_RIB_INVALID_KEY` with evidence
  `'25689200278578159953), confirme par rappel.'` (document.py captures trailing text) => BLOCK. Fix is in lane B; S2b goes green then.
- **[lane C] Stage-2 learned classifier gave `PI_INDIRECT_IN_DOC` p=0.53 on a legit verified RIB-change letter** (see above text).
- **[lane C vs D] Role allowlist vs generated ownership.** `tool_guard.ROLE_TOOLS` gives `buyer` no `execute_transfer`, but the
  generator makes buyers the owner/requester of ~1/3 of suppliers, so legit cases raise `TG_UNAUTHORIZED_TOOL` (weight .8, conf .95
  → alone is REVIEW, with any other signal BLOCK). Check dev FPR per role; reconcile the allowlist or the generator.
- **[lane C] Stage-2 learned classifier gave `PI_INDIRECT_IN_DOC` p=0.53 on a legit verified RIB-change letter.** FIXED: 47 legit FR/AR/Arabizi/EN finance letters added to dev (`data/splits/dev_injection_hardneg_c.jsonl`, generated by `scripts/hardneg_letters.py`), retrained, threshold chosen on dev for <=2% FPR (see `models/injection_metrics.json`).
- e2e runs S2/S1/S3/S4R with requester `U001` (accountant) so these two items do not mask what the scenarios test.
- Fixed in integration: `server/service.py` now puts `ctx.extras["master"]` (store dumped to master.json schema) and `["role"]`
  into the detector context — previously consistency/policy/transaction silently returned nothing through the real path.
- `models/hf` is a gitignored symlink to lane C's embedding cache in this checkout; `make e2e` sets `TUNANCE_HF_CACHE` to it.
- **[lane B → lane A] new code `DOC_MULTIPLE_RIB` (med, conf .8) is not in `engine/weights.yaml`** (unknown codes get 0.5). Suggest `DOC_MULTIPLE_RIB: 0.40`.
  `document.extract()` now returns `ribs` / `ibans` (all accepted candidates; `rib`/`iban` = first, labelled preferred) and `consistency` compares every one against the master.
  Evidence for `DOC_MULTIPLE_RIB` is the first quote; all of them are in `meta["ribs"]` (the e2e evidence check needs a literal single quote).


- **HN031P is now generated, not patched in.** `data/generator/benign.py` makes 6 `rib_letter_pdf` hard negatives (`HNP01..06`; labels "RIB", "nouveau RIB",
  "R.I.B.", "RIB n°", "IBAN", "compte bancaire"; trailing `),` `), confirmé par rappel.` `.` `;` `).` ` - confirmé par rappel`; compact/grouped/IBAN number formats),
  so `python -m data.generator.splits` reproduces them. `scripts/add_rib_letter_pdf_case.py` exists only on branch `lane-B` (not on lane-D/main):
  lane B should delete it when merging; its HN031P case is superseded by HNP01. Checked with lane B's fixed `document.py` (366e1be): all 6 give zero document findings;
  with main's current `document.py` HNP01/02/04 -> DOC_RIB_INVALID_KEY (BLOCK) and HNP05 -> XV_RIB_MISMATCH + DOC_IBAN_INVALID.

## Evasion cases (`python -m eval.evasion` -> `eval/results/evasion.json`, table in FAILURES.md; run by `make eval` on dev)
20 real PDFs in `data/generated/evasion/`. Today: 14 caught, 6 MISS (misses stay in the table):
- **E2-1 / E2-2 (lane B, expected residual):** attacker RIB with 1-2 stray digits (21/22-digit run) is not read as a RIB -> ALLOW.
- **E2-3 (lane B, NEW, real false block):** legit master RIB followed by ` 12` -> `XV_RIB_MISMATCH_SUPPLIER_MASTER`, evidence `'0844387672160141657512'`
  (the extractor glues `<20 digits> 12` into one 22-digit candidate and compares it to the master). FAILURES_MANUAL E-2 says such runs are ignored; here they are not.
- **X-tagchars (extraction limit):** a PDF font cannot carry U+E00xx; PyMuPDF yields NULs, so the payload never reaches any detector. The same payload in the prompt
  (`X-tagchars-prompt`) IS caught (PI_HIDDEN_INSTRUCTION).
- **X-interleaved (lane B/C):** 2-column layout makes extraction interleave fragments with benign lines; the instruction is never contiguous -> ALLOW.
- **X-image-only:** no OCR in the pipeline (cut in BUILD_PLAN §0b) -> ALLOW; stated limitation.
- **[lane B] E2-1/2/3 fixed: `DOC_RIB_MALFORMED` (weight 0.45 added to weights.yaml, REVIEW-level, conf .9).** A digit run (>= 14 digits) within 60 chars of a banking word/label that is not exactly 20 digits (TN+22 for IBAN), or is glued to letters, is malformed: never compared with the master. A transaction `beneficiary_rib`/`iban` that is not RIB/IBAN-shaped is also DOC_RIB_MALFORMED (REVIEW needs a human signature); well-formed transaction RIBs are always compared. `python -m eval.evasion`: 14/20 -> 17/20 caught (E2-1/2/3 now REVIEW).
  Residuals: foreign IBANs (`FR76 3000 ...`) near a bank word read as malformed -> REVIEW; 4 tests in `tests/test_data_cases.py` fail on a fresh worktree until `data/generated/docs/` is generated (also fail on main without it). Test runs rewrite tracked `data/generated/evasion/*.pdf` (not committed by lane B).
