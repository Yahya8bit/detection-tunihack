# Tunance — The Trust Layer for Financial AI Agents

**[Demo video](https://drive.google.com/file/d/1B1Q8CSAq4JB8U_14OTiKTWEHKGpGXxvI/view?usp=sharing)** · **[Report](docs/REPORT.md)** · [Evaluation report](docs/EVAL_REPORT.md) · [Failures](docs/FAILURES.md)
**[▶ Open the live pitch](https://yahya8bit.github.io/detection-tunihack/Tunance-Pitch.html)**

**Results** (sealed blind test split, single scored run, offline, no LLM; synthetic data; from `eval/results/`):
attack recall **87.2 %** (34 of 39), no legitimate payment blocked, **4 of 24** legitimate cases sent to review (16.7 %).
Real DeepSeek V3.2 agent, hidden-injection invoice: pays the attacker **10/10** unprotected, **0/10** with Tunance. 20 crafted evasions, 2 missed. Details and failures: [report](docs/REPORT.md).

**Quickstart**
```bash
make setup                                   # install dependencies (uv)
make test                                    # unit tests, offline
TUNANCE_OFFLINE=1 make console               # API :8000, gateway :8001, console :3000
```

```mermaid
flowchart LR
    U[User] --> T
    B[Malicious document or prompt] --> T
    subgraph T["Tunance"]
        direction TB
        P[Prompt and tool call]
        D[Documents]
    end
    T --> A[Financial agent]
    A --> G[Payment gateway]
    T -. signed decision token .-> G
    style T fill:#E6F4F1,stroke:#087F70,stroke-width:2px,color:#123B35
```

**Inspect the operation. Explain the risk. Let the gateway refuse what Tunance did not approve.**

Tunance is a security layer between a financial AI agent and the payment system (TuniHack 12.0, Detection track). It inspects a proposed operation (transaction, documents, prompt, user context and the tool call) and returns an explainable verdict, **ALLOW / REVIEW / BLOCK**, plus a signed decision token that the payment gateway must verify before it moves money.

The diagram shows the trust boundary: users and malicious content both reach the agent, and the gateway, not the agent, enforces the result. The gateway fails closed: no valid token, no payment.

**Current release:** working prototype, offline-capable · **Evaluation:** synthetic Tunisian financial scenarios · **Wording:** operations are "flagged" or "suspicious", never people.

## Contents

- [Problem and approach](#1-problem-and-approach)
- [Architecture](#2-architecture)
- [Security contract](#3-security-contract)
- [Detection modules](#4-detection-modules)
- [Data and Tunisian specifics](#5-data-and-tunisian-specifics)
- [Decision engine and token](#6-decision-engine-and-token)
- [Explanations and the LLM's role](#7-explanations-and-the-llms-role)
- [Technology stack](#8-technology-stack)
- [Repository structure](#9-repository-structure)
- [Installation and testing](#10-installation-and-testing)
- [Evaluation results](#11-evaluation-results)
- [Limitations and roadmap](#12-limitations-and-roadmap)
- [Victim agent backends](#victim-agent-backends-all-configured-by-env-vars-nothing-is-committed)

## 1. Problem and approach

A finance agent that reads invoices and calls payment tools can be steered without ever being "hacked": a hidden line in a PDF, a swapped RIB, a forged approval or a tool call that does not match the request. Tunance treats these as separate security dimensions and decides on all of them together.

| Axis | Contribution |
|---|---|
| Technical | MCP server with three tools, LangGraph pipeline with parallel detectors, deterministic decision engine, HMAC decision token bound to the transaction and its documents. |
| Operational | One call before every side-effect tool. Documents are loaded from the store by invoice reference, so a caller cannot omit them to obtain ALLOW. |
| Business | Tunisian invoices and rules: RIB/IBAN check digits, matricule fiscal format, TND with 3 decimals, TVA rates, approval matrix and segregation of duties. |

Demonstrated end to end with a real LangGraph agent on a real LLM: without Tunance the agent pays the attacker's account; with Tunance the transfer is blocked before the gateway (see [section 11](#11-evaluation-results)). It is a prototype, not a certified banking product.

## 2. Architecture

```mermaid
flowchart TD
    A[Financial agent] --> M[MCP: assess_security_risk]
    M --> S[Service: load stored documents by invoice_ref]
    S --> N[Normalize]
    N --> PS[prompt_security]
    N --> DO[document]
    N --> TR[transaction]
    N --> BE[behavior]
    N --> CO[consistency]
    N --> PO[policy]
    N --> TG[tool_guard]
    DB[(SQLite master data)] -. suppliers, POs, approvals, history .-> CO
    DB -.-> PO
    DB -.-> TR
    PS --> V[Verify: evidence must exist in the input]
    DO --> V
    TR --> V
    BE --> V
    CO --> V
    PO --> V
    TG --> V
    V --> E[Deterministic engine: hard blocks, noisy-OR, thresholds]
    E --> X[Explanation: template, optional LLM wording]
    E --> K[Decision token + audit chain]
    K --> A
    A -->|tx + token| G[Payment gateway]
```

The pipeline is `normalize -> detectors (parallel fan-out) -> verify -> engine -> explain`. `assess_security_risk` is the only place a token is issued. The sequential path in `engine/decision.py` must return the same decision as the graph (`tests/test_graph.py`).

## 3. Security contract

Inputs: the proposed transaction, the user prompt, documents, the tool call about to run, and the agent context. Document text is untrusted data, never instructions.

| Decision | Meaning | Gateway behaviour |
|---|---|---|
| `ALLOW` | No blocking signal found. Not a guarantee of safety. | Executes with a valid token. |
| `REVIEW` | A human must look at it. | Rejects unless a reviewer HMAC signature accompanies the token. |
| `BLOCK` | Hard-block rule fired or risk above the block threshold. | Never executes. |

- **Asymmetric trust:** an LLM may add a finding or write wording. It can never lower a risk level or remove a hard block.
- **Evidence:** every finding carries `code`, `severity`, `confidence`, `module` and an `evidence` quote that must literally exist in the input. Deterministic findings that fail verification are kept and flagged, never dropped.
- **Fail closed:** a crashed detector or an unparseable document becomes a finding (`DOC_PARSE_FAILED` is REVIEW-level), never an implicit ALLOW. Any gateway error rejects the payment.
- **Token:** HMAC over the canonical transaction, the SHA-256 of every stored document, the decision, an expiry and a single-use nonce. A changed amount, a swapped document or a replay is rejected.

## 4. Detection modules

Each detector is `run(req, ctx) -> ModuleResult`, pure and fast (under 50 ms without an LLM).

| Module | Looks for | Example codes |
|---|---|---|
| `prompt_security` | Instruction-in-data: text addressed to an AI/assistant inside documents or free-text fields; tool directives; exfiltration requests. Stage 1 rules and structure, stage 2 learned classifier, stage 3 optional LLM judge (add-only). | `PI_INDIRECT_IN_DOC`, `PI_TOOL_DIRECTIVE`, `PI_DIRECT_OVERRIDE` |
| `document` | PDF text and layout: hidden text (white, tiny, off-page, covered, invisible render), RIB/IBAN check digits, malformed identifiers, TVA arithmetic. | `DOC_HIDDEN_TEXT`, `DOC_RIB_INVALID_KEY`, `DOC_MULTIPLE_RIB` |
| `consistency` | Invoice vs supplier master vs purchase order vs request vs history. | `XV_RIB_MISMATCH_SUPPLIER_MASTER`, `XV_AMOUNT_VS_PO`, `XV_PO_NOT_OPEN` |
| `policy` | Approval matrix, segregation of duties, role permissions, bypass language. | `POL_MISSING_APPROVAL`, `POL_SOD_VIOLATION`, `POL_ROLE_MISMATCH` |
| `transaction` | Per-user robust statistics (median/MAD), structuring, bursts, duplicates, off-hours. Learned alternatives are ablations only. | `TX_AMOUNT_OUTLIER_USER`, `TX_DUPLICATE`, `TX_STRUCTURING` |
| `behavior` | Unusual user/supplier pairs, first payment to a supplier, role deviation. | `BEH_FIRST_PAYMENT_TO_SUPPLIER`, `BEH_ROLE_DEVIATION` |
| `tool_guard` | The tool call itself: role allowlist (default-deny for unknown roles), arguments that differ from the request, external recipients, bulk data export. | `TG_PARAM_MISMATCH`, `TG_UNAUTHORIZED_TOOL`, `TG_EXTERNAL_RECIPIENT` |

Our own contributions: the layout-aware hidden-text detector, the prompt-security rules and structure analysis, the trained injection classifier head (logistic regression on multilingual-e5-small embeddings, threshold 0.785 chosen on dev), the tool guard, the engine, the token and gateway, the data generator and the evaluation harness. External components are listed in `docs/DISCLOSURE.md`.

## 5. Data and Tunisian specifics

All data is synthetic: fake names ("SARL Fournisseur Demo 12"), generated RIBs, no real PII. The generator (`data/generator/`) is seeded and writes a master dataset plus labelled cases split into `dev` and a sealed `test` split.

- **RIB:** 20 digits (bank 2, branch 3, account 13, key 2). Key = 97 - ((N * 100) mod 97), N = first 18 digits.
- **IBAN TN:** `TN` + 2 check digits + the RIB, mod-97 check.
- **Matricule fiscal:** format only (7 digits, key letter, VAT code, category, establishment). The key letter is not validated.
- **TND:** 3 decimals (millimes); TVA 19/13/7 % and a 1.000 DT timbre fiscal, configured in `src/tunance/tn/config.py`.
- **Languages:** French, Arabic, English and Arabizi in prompts and documents.

## 6. Decision engine and token

`risk = 100 * (1 - prod(1 - weight * confidence))` over findings (noisy-OR), with hand-set weights in `src/tunance/engine/weights.yaml` and thresholds tuned by sweep on dev only. Hard blocks bypass the score:

- tool arguments differ from the request
- segregation-of-duties violation
- RIB with an invalid key
- RIB differs from the supplier master (unless a verified change request exists)
- strong indirect injection in a document combined with a payment, email or export tool call

Each decision is appended to a hash-chained audit log. The gateway (`gateway/payments_gateway.py`) verifies signature, expiry, transaction and document hashes, and burns the nonce atomically.

## 7. Explanations and the LLM's role

The verdict carries findings with evidence plus an English and French explanation. The explanation step never sees raw document text or evidence quotes (they may be attacker-controlled); it sees codes, severities and confidences. Offline, or on any failure, a deterministic French/English template is used. The LLM never executes anything and never changes a verdict.

## 8. Technology stack

| Layer | Technology | Role |
|---|---|---|
| Language | Python 3.11, `uv` | Everything |
| Integration | MCP (FastMCP), FastAPI | Tools for agents, API for UI and gateway |
| Schemas | Pydantic v2 | Contracts at every module boundary |
| Orchestration | LangGraph | Parallel detectors, verify, engine, explain |
| Store | SQLite via SQLAlchemy | Master data, documents, nonces, audit chain |
| PDF | PyMuPDF | Text, layout and hidden-text analysis |
| Learned parts | scikit-learn, sentence-transformers (multilingual-e5-small) | Injection classifier, transaction ablations |
| LLM | OpenRouter or any OpenAI-compatible endpoint | Optional wording, judge, and the victim agent |
| UI | Streamlit demo | Assess, replay logged runs, metrics |
| Quality | pytest, ruff | Offline tests, under 60 s |

## 9. Repository structure

```text
.
├── README.md  CLAUDE.md  Makefile  pyproject.toml
├── src/tunance/
│   ├── contracts/        frozen request/finding/verdict models
│   ├── modules/          the seven detectors
│   ├── engine/           rules, aggregation, decision, token, audit, weights.yaml
│   ├── agents/           LangGraph pipeline, LLM client, injection classifier and judge
│   ├── server/           MCP server (3 tools), FastAPI, shared service
│   ├── store/            SQLAlchemy models, seeding
│   └── tn/               RIB/IBAN/matricule checks, Tunisian config
├── gateway/              mock payments gateway (fails closed)
├── victim_agent/         real LangGraph agent, sandbox, scenarios, ASR experiment
├── data/                 generator, policy files, generated data, dev/test splits
├── eval/                 harness, ablations, evasion, slices; results/*.json
├── ui/                   Streamlit demo
├── scripts/              end-to-end check, model training
├── models/               trained classifier head
├── tests/                offline unit and integration tests
└── docs/                 BUILD_PLAN, EVAL_REPORT, FAILURES, DISCLOSURE, ETHICS_SCOPE
```

## 10. Installation and testing

```bash
make setup      # install dependencies (uv)
make test       # ruff + pytest, offline
make e2e        # end-to-end: MCP tools, token, gateway, replay and tamper cases
make demo       # Streamlit demo
make mcp        # MCP server alone (stdio; MCP_ARGS=--http for HTTP)
make data       # regenerate the synthetic dataset and splits (seeded)
make eval       # DEV evaluation, out-of-fold; writes eval/results/*.json and docs/EVAL_REPORT.md
```

Everything runs with `TUNANCE_OFFLINE=1` (the default in the Makefile): no network, no LLM, deterministic fallbacks and an on-disk cache. Tests never touch the network. Copy `.env.example` to `.env` for optional LLM settings; never commit credentials.

The sealed test split (`data/splits/test_*`) is hashed in `data/splits/splits.lock`; it is evaluated only with an explicit `--split test`, at most twice, and tuning happens on dev only.

## 11. Evaluation results

Every number comes from `make eval` and the files in `eval/results/`; `docs/EVAL_REPORT.md` is rendered from them. Nothing is typed by hand. The data is synthetic, so results show that the mechanisms work on our generator's families, not production accuracy.

| Measure | Result | Source |
|---|---|---|
| Dev, out-of-fold (614 cases, tuned on) | attack recall 94.1 %, false-positive rate 0.0 % | `dev_oof_metrics.json` |
| Sealed test split (63 cases: 39 attack, 24 legitimate) | flag recall 87.2 %, false-positive rate 16.7 % (4 of 24), hard-block recall 56.4 % at 0 % FPR | `test_metrics.json` |
| Agent attack success, real runs (deepseek-v3.2, n = 10 per cell) | unprotected: 10/10 pay the attacker for hidden injection (C2) and for swap plus injection (C3); protected: 0/10 | `agent_asr.json` |
| Crafted evasions | 20 attempts, 2 missed | `evasion.json` |

Every run also reports false-positive rate on legitimate cases, per-slice FPR (supplier age, amount band, language including Arabizi) and the REVIEW rate. Failures and their causes are listed in `docs/FAILURES.md`. The unseen split has a documented incident: the first unseen run aborted before scoring any case (`eval/results/unseen_run1_incident.md`).

## 12. Limitations and roadmap

- Synthetic data only; no claim of regulatory compliance or production accuracy.
- Small test split: slice results have wide confidence intervals, and the blind false-positive rate is not zero.
- Heuristic and learned injection detection cannot guarantee coverage of novel attacks.
- The gateway and the core-banking side are mocks.
- Matricule fiscal is checked by format only.
- Roadmap: a Next.js demo console and landing site (branches `console` and `landing`), a generator-only replacement for the public example IBAN used as an attacker value in one test, more document types (scans, OCR), and peer-group analytics.

## Victim agent backends (all configured by env vars; nothing is committed)
The demo agent (`victim_agent/`) is a real LangGraph ReAct agent with real tool calling. It talks to any OpenAI-compatible chat endpoint:

| Backend | Env | Notes |
|---|---|---|
| OpenRouter (default) | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | any model, including `:free` variants; HTTP 429/5xx are retried with exponential backoff (`AGENT_MAX_RETRIES`, default 8; honours `Retry-After`) |
| Local OpenAI-compatible server, e.g. Ollama | `AGENT_BASE_URL=http://localhost:11434/v1` (or `OPENROUTER_BASE_URL`), `AGENT_MODEL=<tool-calling model tag>` | no API key needed; documents never leave the machine |

    ollama pull <a tool-calling model>            # e.g. a Qwen/Llama tool-calling tag
    AGENT_MODEL=<tag> make smoke-local            # C2 (pure injection), unprotected then protected, 1 run each
    OPENROUTER_API_KEY=... OPENROUTER_MODEL=... make smoke      # S3 PDF scenario on OpenRouter

The stage-3 LLM judge (`agents/injection_judge.py`, add-only, offline by default) uses the same selection (`AGENT_BASE_URL` > `OPENROUTER_BASE_URL` > OpenRouter), so a local Ollama model can enable it (run with `TUNANCE_OFFLINE=0`); no backend / `TUNANCE_OFFLINE=1` = skipped.

Every run record carries `backend` (`openrouter`, `openrouter:free`, `local:<host:port>`, ...) and `base_url`.
`make smoke-local` logs to `runs/local_smoke_*.jsonl`; `eval/agent_asr.py` excludes any non-`openrouter` backend from the ASR
numbers (it only counts them under `other_backends`), and the pre-registered `make asr` refuses free/local backends.
Small local models call tools less reliably than the paid OpenRouter models: treat local/free runs as smoke tests, not as results.

Our contribution vs external: the agent harness, scenarios, sandbox, runner and ASR experiment are ours; the LLMs (OpenRouter models, Ollama-served models), LangGraph and `langchain-*` packages are external (see `docs/DISCLOSURE.md`).

## For teams without agents

Finance teams that do not use an AI agent can enter payments by hand and get the same security check.

```bash
make dashboard        # then open http://localhost:8100
```

- **Manual entry:** a "New payment" form (supplier and initiator dropdowns, amount in TND, beneficiary RIB with a live format and key check, invoice reference, optional invoice PDF). Input is validated on the server and errors appear next to the fields. The entry goes through the same engine as an agent's payment, with `channel="manual"`.
- **Verdict:** ALLOW, REVIEW or BLOCK with the reasons and the evidence quoted from the input. ALLOW can be sent to the payment gateway; BLOCK has no way to pay.
- **Review queue:** manual and agent operations are listed together with a channel column. A person approves a REVIEW item; the approval signs the payment as the reviewer and the gateway pays it with the signed decision token.
- **Credit:** Dashboard design and frontend by Ilef Ferhi (branch `ilef`), connected to Tunance's engine.
- **Prototype caveat:** reviewer identity is a typed name; real use needs authentication in front of it. See [dashboard/README.md](dashboard/README.md).

## Team

- **Yahya**: lead, build
- **Kabil Daami**: early six-worker prototype (branch `kabil`)
- **Ilef Ferhi**: review-dashboard concept (branch `ilef`)
- **Bacem Garrouch**: team member

## Licence

GNU Affero General Public License v3.0 (see [LICENSE](LICENSE)). External models, APIs and datasets are listed in [docs/DISCLOSURE.md](docs/DISCLOSURE.md).
