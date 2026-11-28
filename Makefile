SHELL := /bin/bash
.SHELLFLAGS := -eo pipefail -c
export TUNANCE_OFFLINE ?= 1
MASTER ?= tests/fixtures/master_small.json
UV ?= $(HOME)/.local/bin/uv
RUN = $(UV) run

setup:
	$(UV) sync
test:
	$(RUN) ruff check src tests gateway && $(RUN) pytest -q
seed:
	$(RUN) python -m tunance.store.seed $(MASTER)
data:
	@echo "data: not implemented (lane D: data/generator)"
eval:
	@echo "eval: not implemented (lane D: eval/run_eval.py)"
demo:
	@echo "demo: not implemented (P2)"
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
cli:
	$(RUN) python -m tunance.cli assess $(FILE)
.PHONY: setup test seed data eval demo mcp cli e2e smoke smoke-local asr
