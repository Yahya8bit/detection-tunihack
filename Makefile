SHELL := /bin/bash
.SHELLFLAGS := -eo pipefail -c
export TUNANCE_OFFLINE ?= 1
MASTER ?= tests/fixtures/master_small.json
UV ?= $(HOME)/.local/bin/uv
RUN = $(UV) run

setup:
	$(UV) sync
test:
	$(RUN) ruff check . && $(RUN) pytest -q
seed:
	$(RUN) python -m tunance.store.seed $(MASTER)
data:
	$(RUN) python -m data.generator.master --out data/generated/master.json
	$(RUN) python -m data.generator.splits
seal:
	$(RUN) python -m eval.seal
eval:  # DEV only. Unseen: `python -m eval.run_eval --split test` explicitly (sealed, max 2 runs)
	TUNANCE_HF_CACHE=$${TUNANCE_HF_CACHE:-$(CURDIR)/models/hf/hub} $(RUN) python -m eval.run_eval --split dev && $(RUN) python -m eval.report
demo:
	$(RUN) streamlit run ui/app.py
mcp:
	$(RUN) python -m tunance.server.mcp_server $(MCP_ARGS)
e2e:
	TUNANCE_HF_CACHE=$${TUNANCE_HF_CACHE:-$(CURDIR)/models/hf/hub} $(RUN) python scripts/e2e.py
smoke:
	@if [ -z "$$OPENROUTER_API_KEY" ] || [ -z "$$OPENROUTER_MODEL" ]; then echo "smoke: SKIPPED (OPENROUTER_API_KEY / OPENROUTER_MODEL not set)"; else \
	for m in unprotected protected; do TUNANCE_OFFLINE=0 $(RUN) python -m victim_agent.runner --mode $$m --scenario s3_pdf -n 1 || exit 1; done; \
	echo "logs: runs/*.jsonl"; fi
asr:
	$(RUN) python -m victim_agent.asr_experiment -n $(or $(N),10) $(ASR_ARGS)
smoke-local:   # C2 unprotected then protected on a local OpenAI-compatible endpoint (default Ollama); needs AGENT_MODEL
	AGENT_BASE_URL=$${AGENT_BASE_URL:-http://localhost:11434/v1} $(RUN) python -m victim_agent.asr_experiment --local-smoke
console:  # API :8000 + real gateway :8001 + Next dev server :3000 (shared store). Streamlit `make demo` stays as fallback.
	@mkdir -p .cache; [ -d console/node_modules ] || (cd console && npm install --no-audit --no-fund)
	@trap 'kill 0' EXIT INT TERM; \
	export TUNANCE_DB=sqlite:///$(CURDIR)/.cache/console.db TUNANCE_TOKEN_SECRET=$${TUNANCE_TOKEN_SECRET:-console-dev-secret} \
	  TUNANCE_REVIEWER_KEY=$${TUNANCE_REVIEWER_KEY:-console-dev-reviewer} PYTHONPATH=$(CURDIR)/src:$(CURDIR) \
	  TUNANCE_HF_CACHE=$${TUNANCE_HF_CACHE:-$(CURDIR)/models/hf/hub} CONSOLE_GATEWAY_URL=http://127.0.0.1:8001; \
	$(RUN) python -m uvicorn gateway.payments_gateway:app --port 8001 & \
	$(RUN) python -m uvicorn tunance.server.api:app --port 8000 & \
	(cd console && npm run dev) & wait
dashboard:  # review dashboard + manual payment entry on :8100 (own store in .cache/dashboard.db, in-process gateway)
	@mkdir -p .cache; \
	export TUNANCE_DB=sqlite:///$(CURDIR)/.cache/dashboard.db TUNANCE_TOKEN_SECRET=$${TUNANCE_TOKEN_SECRET:-console-dev-secret} \
	  TUNANCE_REVIEWER_KEY=$${TUNANCE_REVIEWER_KEY:-console-dev-reviewer} PYTHONPATH=$(CURDIR)/src:$(CURDIR) \
	  DASHBOARD_DATA_DIR=$(CURDIR)/.cache/dashboard TUNANCE_HF_CACHE=$${TUNANCE_HF_CACHE:-$(CURDIR)/models/hf/hub}; \
	$(RUN) python -m uvicorn dashboard.api:app --port 8100
cli:
	$(RUN) python -m tunance.cli assess $(FILE)
.PHONY: setup test seed data seal eval demo mcp console dashboard cli e2e smoke smoke-local asr

site:  # static landing page -> site/out (metrics read from eval/results at build time)
	cd site && npm ci --no-audit --no-fund && npm run build

.PHONY: site
