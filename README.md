# Tunance — a security layer for financial AI agents

TuniHack 12.0 · Detection track · defensive use only · synthetic data only

**The threat.** A financial AI agent reads invoices and prepares payments. An attacker can hide instructions in a PDF,
swap a supplier's RIB, or manipulate the prompt, and the agent will pay. Nothing checks the operation before money moves.

**What Tunance does.** It sits between the agent and the payment system. It inspects the proposed operation (transaction,
documents, prompt, tool call, user and supplier context) and returns an explainable verdict, **ALLOW / REVIEW / BLOCK**,
with the evidence behind it. The payment gateway only executes with a valid signed decision token bound to the inspected
documents. It fails closed, and a REVIEW needs a human signature.

**Role of AI.** A deterministic core (rules plus calibrated aggregation) makes the decision. Our own trained injection
classifier (multilingual-e5-small embeddings, external, plus a logistic regression we train) adds findings. An LLM may add a
finding or write an explanation but can never lower a risk or remove a hard block.

## Run it

Requirements: Python 3.11, [`uv`](https://docs.astral.sh/uv/), and Node 20+ for the web console. Everything runs offline
(`TUNANCE_OFFLINE=1`, the default); no API key is needed.

    make setup          # install Python dependencies
    make test           # unit tests (offline)
    make seed           # create the SQLite store with synthetic master data
    make demo           # Streamlit demo UI (every view uses the real engine, gateway and recorded runs)
    make console        # Next.js console :3000 + API :8000 + payments gateway :8001
    make mcp            # the MCP server alone (stdio); MCP_ARGS=--http for HTTP
    make cli FILE=tests/fixtures/stub_request.json     # assess one request from the command line

The injection classifier needs the sentence-embedding model in a local cache. If `models/hf/hub` is missing, download
`intfloat/multilingual-e5-small` once (internet needed that one time) or point `TUNANCE_HF_CACHE` at an existing copy. The
trained classifier itself (`models/injection_lr.joblib`) is committed.

## Evidence

Every number in the docs is generated from `eval/results/*.json` by `make eval` (`eval/report.py` writes
`docs/EVAL_REPORT.md` and `docs/FAILURES.md`); nothing is typed by hand. Read `docs/EVAL_REPORT.md` for results, false
positives and per-slice figures, and `docs/FAILURES.md` for the cases the detector misses. Dev numbers are tuned on dev;
only the unseen split is a held-out estimate. The data is synthetic, so these are not production accuracy figures.

## Repository map

| Path | What it is | Own / external |
|---|---|---|
| `src/tunance/engine/` | decision engine, hand-set weights, signed decision token, audit log | own |
| `src/tunance/modules/` | detectors: prompt security, document, transaction, consistency, policy, behaviour, tool guard | own |
| `src/tunance/agents/` | injection classifier, optional LLM judge, LangGraph orchestration, offline-safe LLM client | own code; models external |
| `src/tunance/tn/` | Tunisian checks: RIB key, IBAN, matricule fiscal format | own |
| `src/tunance/server/`, `gateway/` | MCP server, assessment API, fail-closed payments gateway | own |
| `victim_agent/` | the demo agent (LangGraph ReAct) and the attack-success experiment | own; LLM external |
| `data/generator/` | synthetic dataset generator (seeded), `data/splits/` dev and sealed test | own |
| `eval/` | evaluation harness, sealing, report generation | own |
| `ui/`, `console/`, `site/` | Streamlit demo, Next.js console, landing page | own; frameworks external |

All external models, APIs, datasets and libraries are listed in `docs/DISCLOSURE.md`. Scope and ethics: `docs/ETHICS_SCOPE.md`.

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
