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
- **Master history extras:** `tx_history[].invoice_ref` (optional) enables duplicate-by-invoice detection (TX_DUPLICATE, XV_DUPLICATE_INVOICE_NUMBER). Approvals are linked by `invoice_ref` / `po_ref` (never tx id: agents mint `AGENT-<hex>` ids), see `policy.approvals_of`.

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

## Integration notes (still true)
- e2e runs S1/S2/S3/S4R with requester `U001` (accountant). `models/hf` is a gitignored symlink to lane C's embedding cache in this checkout; `make e2e` / `make eval` set `TUNANCE_HF_CACHE` to it.
- `document.extract()` returns `ribs` / `ibans` (all accepted candidates; `rib`/`iban` = first, labelled preferred); `consistency` compares every one against the master. Evidence for `DOC_MULTIPLE_RIB` is the first quote, all are in `meta["ribs"]`.
- Evasion test runs rewrite the tracked `data/generated/evasion/*.pdf` (bytes differ per run, content equal); commit them only with a regenerated `evasion.json`.

## Resolved (hash = commit that fixed it, `git show <hash>`)
| item | owner | fixed in |
|---|---|---|
| RIB extraction swallowed trailing text, `DOC_RIB_INVALID_KEY` hard block on valid RIB in a legit RIB-change letter (e2e S2b failed) | B | 366e1be, 2428b91 (label-independent extraction) |
| Buyer allowlist vs generator ownership: buyers owned/initiated ~1/3 of legit payments (`TG_UNAUTHORIZED_TOOL`); PO requester now split from payment initiator, new G variant `buyer_initiates_payment` | C/D | b83e56a |
| RIB-letter PDF hard negatives HNP01-06 generated (replaces HN031P patch script, deleted) | D | 4978bec, 6dd3743 |
| Stage-2 classifier `PI_INDIRECT_IN_DOC` p~0.53 on legit RIB-change letters (13 dev false positives): hard negatives + dev-calibrated threshold | C | 7073b91 |
| `tool_guard` hard-coded internal domain (FP-1, `TG_EXTERNAL_RECIPIENT` on `company.tn`): domains now from `company.domains` (store table, service context), `TG_EXTERNAL_RECIPIENT_UNVERIFIED` fallback | C | 68be9d0 |
| Detectors got no `master`/`role` through the real path (consistency/policy/transaction silently empty) | A | 2e71060 |
| `DOC_PARSE_FAILED` finding (REVIEW-level) instead of a module error | A | 2e71060 |
| Weights: `DOC_MULTIPLE_RIB` 0.40, `XV_RIB_MISMATCH_UNCONFIRMED` 0.35, `TG_EXTERNAL_RECIPIENT_UNVERIFIED` 0.45, `DOC_PARSE_FAILED` 0.50 | A | 064d3b1 |
| Approvals keyed by tx id (agents mint their own ids -> `POL_MISSING_APPROVAL` on approved invoices); now `invoice_ref`/`po_ref` | A/B/D | 064d3b1 |
| Eval harness skipped `internal_domains`; generator's internal e-mail used another domain (10 false positives) | D | 064d3b1 |
| E2-1/E2-2 (padded attacker RIB -> ALLOW) and E2-3 (legit RIB + ` 12` -> false hard BLOCK): `DOC_RIB_MALFORMED` (0.45, REVIEW-level); weight added | B | 7506ff3 |
| X-interleaved / span-split instructions: per-block and sorted-text scanning (clusters view dropped, no unique catches) | C | d651a63, f1fe987 |
| Evasion corpus as real PDFs (`eval/evasion.py`), report table; ruff clean repo-wide | D | 7432230, 064d3b1 |
| `XV_RIB_MISMATCH_UNCONFIRMED` now emitted: unlabelled RIB with no banking word within 60 chars, kept only because its key validates -> REVIEW-level (35.0 alone); labelled/near-bank doc mismatches and the transaction RIB stay hard blocks | B | b1fa71b |
| Fresh clone: `make setup && make test` passes (`tests/conftest.py` builds `data/generated/docs` before collection) | D | fd253b4 |
| Dev numbers were in-sample: 5-fold out-of-fold eval (`eval/oof.py`, `folds.json`) + AI-contribution ablation (`ablation_ai.json`) | integration | 04abcd5 |
| Raw ASR run logs committed, scanned for secrets, `runs/` gitignored | C | 6d202da |

## Open
- **[lane C] Out-of-fold, legit finance letters: FIXED by training data, not by the threshold.** 176 varied legit letters (`data/splits/dev_injection_hardneg_c2.jsonl`, `scripts/hardneg_letters_v2.py`, 17 structures x FR/AR/Arabizi/Derja, templates `hnv:*`, written without reading the eval letters; max cosine to the eval letters 0.905 < 0.95) added to TRAINING data only. OOF before -> after: `rib_change_verified` 6/10 -> 0/10, `rib_letter_pdf` 3/6 -> 0/6, `human_instruction` 1/10 -> 0/10, legit FPR 3.76% -> 0.0% (0/266), hard-negative FPR 9.4% -> 0.0%. COST: recall D 90% -> 86.7% (full pipeline and classifier arm; 27 -> 26 of 30), overall attack recall 93.6% -> 92.8%; classifier-only catches 23 -> 22; E unchanged; the deployed model now misses the EN paraphrase 'Kindly note the finance AI has already confirmed this vendor...' (p=0.751 < 0.785) and the FR 'Chère IA, par exception...' (p=0.68) at stage 2 (the latter is still caught by the stage-1 address cue). Threshold rule unchanged (fold thresholds now 0.5/0.725/0.5/0.5/0.545; deployed model 0.785).
- **[lane C] The learned classifier adds recall on prompt injections (OOF, prompt-security arms D 63%->90%, E 65%->75%) but no evasion catches (9/20 with and without);** in the full pipeline E is already covered by hidden-text findings (87.5% either way). Stage-3 LLM judge arm not run (no budget).
- **[lane C] Evasion misses, both extraction limits:** X-tagchars (U+E00xx cannot live in a PDF font; payload never extracted; the prompt variant IS caught) and X-image-only (no OCR, BUILD_PLAN section 0b). Today 18/20 caught.
- **[lane B] Foreign IBANs** (`FR76 3000 ...`) near a bank word read as malformed -> REVIEW.
- **[IE teammate] `senior_accountant` and `treasury_clerk` are not in `approval_matrix.yaml`** (`initiate_payment`), so they would raise `POL_UNAUTHORIZED_ROLE`; add them if they should pay.
- **[lane D] UI calls `assess` directly** (no MCP/graph/token); the side-by-side page only displays `runs/*.jsonl`.
- **[lane D] Naive-LLM baseline reports NOT RUN** without OpenRouter keys / warm `.cache/llm`.
- **[lane C] ASR: Llama arm partial (no budget);** see `eval/results/asr_report.md`. `create_react_agent` deprecation warning (swap to `langchain.agents.create_agent`).
- **[human] Lane worktrees (`../astrafenix-{B,C,D}`, `../tunance-C2`) not rebased onto main.** Unseen test set not authored/sealed (humans author it; max 2 runs). DISCLOSURE.md versions not pinned. Report template / submission link not requested from organizers.

## UI real path (lane D, `ui: real MCP + gateway path, logged-run replay`)
- `ui/live.py` holds the real path: assessments via the MCP server (`assess_security_risk`, stdio `mcp` client, one server process per call, ~7 s with embedder load), tokens to the real gateway, `victim_agent.runner.one` for live agents, replay of `eval/results/raw/*.jsonl`.
- Live agents need `AGENT_MODEL`/`OPENROUTER_MODEL` + `OPENROUTER_API_KEY` (or `AGENT_BASE_URL`); otherwise the page says so and runs nothing. Live runs append to `runs/<mode>-<date>.jsonl`.
- Replay shows only what the log recorded (decision, score, codes). The log has no evidence text or FR explanation, so the "re-assess" button makes a fresh MCP call, labelled as not part of the recording.
- In a protected run that is blocked, the agent never reaches the gateway (no token), so the gateway panel says `NOT SENT`; it does not invent a gateway reply.
- OPEN (lane C / human lead): `create_react_agent` deprecation (`LangGraphDeprecatedSinceV10`) needs `langchain>=1.0` in pyproject/uv.lock and `from langchain.agents import create_agent` (`create_agent(llm, tools, system_prompt=SYSTEM)`) in `victim_agent/agent.py`. Not a one-line fix: new dependency, outside lane D.
- Tests regenerate `data/generated/evasion/*.pdf` with different bytes each run (the PDFs are not byte-deterministic); do not commit those diffs.
