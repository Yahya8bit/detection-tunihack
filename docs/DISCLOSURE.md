# Disclosure — external models, APIs, datasets, libraries

| Name | Version | Licence | Use | Own or external |
|---|---|---|---|---|
| OpenRouter API (LLM, model via `OPENROUTER_MODEL`) | TBD | provider ToS | optional extraction/judge/explanation; offline fallback exists | external |
| Local OpenAI-compatible LLM server, e.g. Ollama (`AGENT_BASE_URL`, `AGENT_MODEL`) | user-chosen model tag | server and model licences apply (check the chosen model's licence) | optional victim-agent backend and, via `OPENROUTER_BASE_URL`-style config, the on-prem path: the LLM runs on the bank's own machine so no document leaves it; demo/eval use synthetic data only | external |
| pydantic, httpx, PyYAML | see uv.lock | MIT/BSD | contracts, HTTP, config | external |
| PyMuPDF (later) | TBD | AGPL | PDF parsing | external |

Own contribution: contracts, detectors, decision engine, token/gateway, data generator, eval harness, trained classifiers.
