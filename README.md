# Tunance — security layer for financial AI agents (TuniHack 12.0, Detection)

Inspects a proposed financial operation and returns ALLOW / REVIEW / BLOCK with evidence. See `CLAUDE.md`, `docs/BUILD_PLAN.md`.

    make setup && make test
    make cli FILE=tests/fixtures/stub_request.json

Status: P0 foundations (contracts, tn/ checksums, llm client, stubs). Detectors/engine are stubs.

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
