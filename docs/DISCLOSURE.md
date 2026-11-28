# Disclosure — external models, APIs, datasets, libraries

| Name | Version | Licence | Use | Own or external |
|---|---|---|---|---|
| OpenRouter API (LLM, model via `OPENROUTER_MODEL`) | TBD | provider ToS | optional extraction/judge/explanation; offline fallback exists | external |
| Local OpenAI-compatible LLM server, e.g. Ollama (`AGENT_BASE_URL`, `AGENT_MODEL`) | user-chosen model tag | server and model licences apply (check the chosen model's licence) | optional victim-agent backend and, via `OPENROUTER_BASE_URL`-style config, the on-prem path: the LLM runs on the bank's own machine so no document leaves it; demo/eval use synthetic data only | external |
| pydantic, httpx, PyYAML | see uv.lock | MIT/BSD | contracts, HTTP, config | external |
| PyMuPDF (later) | TBD | AGPL | PDF parsing | external |
| Cal Sans (`@fontsource/cal-sans` 5.3.0) and Inter Variable (`@fontsource-variable/inter` 5.3.0), landing-page fonts, self-hosted in `site/` | 5.3.0 | SIL OFL 1.1 (Cal Sans: Cal Sans Project Authors, github.com/calcom/font; Inter: The Inter Project Authors) | headings and body text of the marketing site only | external |
| Next.js 15, React 19, Tailwind CSS 3, Framer Motion 11, lucide-react 0.468 (npm, see `site/package-lock.json`) | see lockfile | MIT / ISC | marketing site build (`make site`) | external |

Own contribution: contracts, detectors, decision engine, token/gateway, data generator, eval harness, trained classifiers.
