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
cli:
	$(RUN) python -m tunance.cli assess $(FILE)
.PHONY: setup test seed data eval demo mcp cli
