# CLAUDE.md — Tunance (TuniHack 12.0, Detection track)

You are helping a 4-person student team build **Tunance** in under ~14 hours.
Tunance = security layer between a financial AI agent and the payment system. It inspects a proposed
financial operation (transaction + documents + prompt + user context + tool call) and returns an
**explainable verdict: ALLOW / REVIEW / BLOCK**, plus a signed decision token the payment gateway must verify.

Read `docs/BUILD_PLAN.md` before doing anything. This file is the short list of non-negotiable rules.

## Non-negotiable rules
1. **Deterministic core.** The final decision comes from `engine/` (rules + calibrated aggregation). An LLM may
   *add* a finding or write an explanation. It may NEVER lower a risk level or remove a hard-block. Asymmetric trust.
2. **Works offline.** Everything must run with `TUNANCE_OFFLINE=1` (no network, no LLM): LLM calls go through
   `agents/llm.py`, which has an on-disk cache and a deterministic fallback. Tests never touch the network.
3. **No invented numbers.** Every metric in any doc comes from `make eval`, which writes `eval/results/*.json`.
   `eval/report.py` renders `docs/EVAL_REPORT.md` from those files. Never hand-type a metric.
4. **Test split is sealed.** Do not train, tune thresholds, or write rules while looking at `data/splits/test_*`.
   `data/splits/splits.lock` stores SHA256 of the test files; `make eval` fails if they changed after being sealed.
   Tuning happens on `dev` only.
5. **Synthetic data only.** No real PII, no real RIBs/matricules of real companies. Use clearly fake names
   (e.g. "SARL Fournisseur Demo 12"). Generated RIBs must pass the real key check unless the scenario is "invalid RIB".
6. **Defensive scope only.** The attack corpus exists to evaluate our own detector in our own sandbox. Do not build
   tooling that targets real systems, real banks, or real people. Keep an `docs/ETHICS_SCOPE.md` accurate.
7. **Contracts are frozen** after Phase 0 (`src/tunance/contracts/`). Changing them needs a human lead's OK
   because 4 parallel sessions depend on them.
8. **Stay in your lane.** Each parallel session owns specific directories (see BUILD_PLAN §12). Do not edit files
   outside your lane; if you need a change elsewhere, write it in `docs/HANDOFF.md` and tell the human.

9. **docs/BUILD_PLAN.md §0b (v2 amendments) overrides the rest of the plan** where they conflict (3 MCP tools, no IsolationForest,
   hand-set weights, token bound to document hashes, REVIEW needs human signature, fail-closed gateway, max 2 unseen runs).
10. **Never let the LLM read raw document text in the explanation step**; evidence quotes come from extracted fields/templates.

11. **Official rules (TuniHack spec book):** demo must show the real prototype — never script, fake or hard-code agent
    behaviour or results. Keep `docs/DISCLOSURE.md` listing every external model, API, dataset (name, version, licence, use).
    Mark in code/README what is our own contribution vs external. Synthetic/public data only.
12. **Own the AI:** the learned injection classifier and the anomaly-model ablation are core, not optional. Every eval run
    reports FPR on legitimate cases, per-slice FPR (supplier age, amount band, language incl. Arabizi), and REVIEW rate.
13. Wording rule: user-facing text says "operation flagged / suspicious", never accuses a person.
15. Never pipe `make test` (or any check) into `tail`/`grep`/`head`; a failed check must fail the command.

## Stack
Python 3.11, `uv`, pydantic v2, FastAPI, FastMCP (check current docs before coding the server), LangGraph,
scikit-learn, pandas/numpy, PyMuPDF, SQLite via SQLAlchemy (Postgres is a config switch, not a hackathon goal),
Streamlit for the demo UI, pytest, ruff. LLM via OpenRouter (`OPENROUTER_API_KEY`, `OPENROUTER_MODEL` env).

## Commands (create these in Phase 0; keep them working)
- `make setup`   install deps
- `make test`    unit tests (offline, < 60 s)
- `make seed`    create SQLite + synthetic master data
- `make data`    generate dataset + splits (seeded)
- `make eval`    run full evaluation -> eval/results/*.json -> docs/EVAL_REPORT.md + docs/FAILURES.md
- `make demo`    start MCP server + gateway + Streamlit side-by-side demo
- `make mcp`     run the MCP server alone (stdio + http)

## Conventions
- Type hints everywhere; pydantic models at every module boundary; ruff clean.
- Every detector: `def run(req: AssessmentRequest, ctx: Context) -> ModuleResult` — pure, fast (<50 ms without LLM).
- Every finding carries `code`, `severity`, `confidence`, `evidence` (a literal quote or field reference that exists in
  the input — the verification step checks this), and `source` (module name).
- Small commits, message format `area: what` (e.g. `engine: add hard-block for RIB mismatch`).
- When finishing a task: run `make test`, then state what changed and what is NOT done.

## Tunisian specifics (verified)
- RIB = 20 digits: bank(2) + branch(3) + account(13) + key(2). Key = 97 − ((N·100) mod 97) where N = first 18 digits.
- IBAN TN = "TN" + 2 check digits + the 20-digit RIB (24 chars), standard mod-97 check.
- Matricule fiscal = 7 digits + key letter (not I, O, U) + VAT code (A,B,P,D,N) + category (M,P,C,E,F) + 3-digit
  establishment (000 = head office), e.g. `0000120/H/P/M/000`. We validate FORMAT only; do not claim to validate the key letter.
- TND has 3 decimals (millimes). Invoices carry TVA (19/13/7 %) and often a 1.000 DT timbre fiscal — verify rates
  against a current source before hard-coding; keep them in `tn/config.py`.
- E-invoicing: TTN "El Fatoora", TEIF XML format (obligation extended to service providers from 1 Jan 2026).
