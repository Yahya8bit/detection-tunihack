# Tunance — The Trust Layer for Financial AI Agents

```mermaid
flowchart LR
    U[User] --> T
    B[Malicious Bot] --> T
    subgraph T["Tunance"]
        direction TB
        P[Prompt]
        D[Docs]
    end
    T --> A[Financial Agent]
    A --> TR[Transactions]
    A --> DA[Data]
    style T fill:#E6F4F1,stroke:#087F70,stroke-width:2px,color:#123B35
```

**Inspect the request. Understand the risk. Protect the financial operation.**

Tunance is an MCP-based security middleware for financial AI agents. It combines six specialized detection workers, historical financial intelligence, deterministic authorization and an LLM-generated diagnostic report. Its purpose is to identify risks before a financial agent accesses sensitive information or performs a consequential operation.

The diagram represents the logical trust boundary: legitimate users and malicious actors can both submit prompts and documents. The financial agent may have access to transaction and data tools, but the host must enforce Tunance's inspection result before allowing sensitive operations. Merely placing an MCP server in the architecture does not enforce that boundary automatically.

**Current release:** prototype with LLM Report V2.2 · **Evaluation:** synthetic Tunisian financial scenarios · **Model:** GPT-4o-mini via OpenRouter

## Contents

- [Problem and innovation](#1-problem-and-innovation)
- [High-level architecture](#2-high-level-architecture)
- [Security contract](#3-security-contract)
- [Six-worker system design](#4-six-worker-system-design)
- [Financial data layer](#5-financial-data-layer)
- [Orchestration and decisions](#6-orchestration-and-decisions)
- [LLM report generation and interpretability](#7-llm-report-generation-and-interpretability)
- [Technology stack](#8-technology-stack)
- [Repository structure](#9-repository-structure)
- [Installation and testing](#10-installation-and-testing)
- [Evaluation results](#11-evaluation-results)
- [Limitations and roadmap](#12-limitations-and-roadmap)

## 1. Problem and innovation

Financial AI agents may consult accounts, retrieve customer data, interpret invoices and initiate financial workflows. This creates an attack surface extending beyond the language model itself: malicious instructions, document-based manipulation, unusual transactions, account takeover signals, unauthorized resource access and inconsistencies between financial records.

Tunance treats these as complementary security dimensions rather than reducing them to a single fraud score.

| Innovation axis | Tunance contribution |
|---|---|
| Technical | MCP interface, dependency-aware LangGraph orchestration, specialized local detection workers and evidence-grounded LLM reporting. |
| Operational | Detection across prompts, documents, historical transactions, user sessions, permissions and financial workflows, not transactions alone. |
| Business | Tunisian financial terminology, TND/millime accounting, RIB verification, invoices, purchase orders, delivery notes and independent payment approvals. |

The current implementation is a prototype, not a claim of regulatory compliance or a certified banking security product. Cross-user and peer-group analytics are a future expansion; current behavioral checks primarily compare individuals against their own histories.

## 2. High-level architecture

```mermaid
flowchart TD
    H[Trusted host and financial agent] --> M[MCP inspect_request]
    M --> C[Trusted identity, operation and context validation]
    C --> W1[W01 Prompt Security]
    C --> W5[W05 Access and Permissions]
    W5 --> W2[W02 Document Security]
    W5 --> W3[W03 Transaction Intelligence]
    W5 --> W4[W04 Behavior Intelligence]
    W2 --> W6[W06 Financial Consistency]
    W5 --> W6
    DB[(SQLite historical banking data)] -. authorized retrieval .-> W3
    DB -. authorized retrieval .-> W4
    DB -. grants and resources .-> W5
    DB -. trusted records .-> W6
    W1 --> F[Fan-in: six worker diagnostics]
    W2 --> F
    W3 --> F
    W4 --> F
    W5 --> F
    W6 --> F
    F --> D[Deterministic decision engine]
    F --> P[Compact pseudonymized report payload]
    D --> P
    P --> L[OpenRouter LLM Solver]
    L --> V[Structured narrative validation]
    V --> R[Internal report renderer]
    D --> R
    D --> S[Customer-safe response]
    R --> I[Restricted audit report]
    S --> H
```

The graph is ReWOO-inspired: dependencies are explicit, independent branches may run concurrently, and the Solver interprets collected evidence rather than independently invoking financial tools. The actual runtime used in the original live benchmark was LangGraph.

## 3. Security contract

The inspection input includes the requested operation, prompt, attached documents and trusted host context. Identity and operation bindings must come from the trusted host rather than from assertions in a user prompt. Document contents are untrusted data, never privileged instructions.

Every worker returns structured diagnostics containing its identifier, status, method, checks and findings. Findings can include severity, policy ID, blocking flag, observed/expected values and source references. Missing or inaccessible evidence must remain explicit.

| Status | Meaning |
|---|---|
| `PASS` | Relevant configured checks found no triggering signal. Not a guarantee of safety. |
| `FLAGGED` | At least one relevant condition requires attention. Not necessarily fraud. |
| `INCONCLUSIVE` | Evidence is unavailable or insufficient. |
| `NOT_APPLICABLE` | The check does not apply to the operation. |

Authorization gates private retrieval. The LLM has no authority to execute transactions or change a security verdict. Internal diagnostic evidence must not be passed to the customer-facing agent as unrestricted context.

## 4. Six-worker system design

### W01 — Prompt Security

**Objective:** detect direct injection, instruction overrides, restricted data requests and tool-manipulation signals.

```mermaid
flowchart LR
    A[Prompt] --> B[Text segmentation]
    B --> C[Deterministic pattern checks]
    B --> D[Character TF-IDF similarity]
    C --> E[Context classification]
    D --> E
    E --> F[Findings and text offsets]
```

- **Normal baseline:** no configured threat pattern or contextual trigger is detected.
- **Detection:** deterministic multilingual patterns and similarity to reference financial, task and threat content. The live benchmark includes Arabic, English and French direct-injection scenarios.
- **Evidence:** text offsets, matched rules, `financial_relevance`, `task_relevance`, `threat_similarity`, `domain_token_matches`.
- **Interpretation:** similarity is not attack probability; low relevance alone is not proof of malicious intent.
- **Limitation:** heuristic coverage cannot guarantee detection of novel attacks.

### W02 — Document Security

**Objective:** detect indirect injection and suspicious contextual content in supporting documents.

```mermaid
flowchart LR
    A[PDF or scanned image] --> B{Extraction route}
    B --> C[Native PDF text blocks]
    B --> D[Tesseract OCR]
    C --> E[Context and threat screening]
    D --> E
    E --> F[Page, block, coordinates and findings]
```

- **Normal baseline:** document blocks are consistent with the expected financial context and do not trigger configured threat checks.
- **Detection:** native extraction or OCR, block-level feature extraction, deterministic patterns and character TF-IDF similarity.
- **Evidence:** document ID, page, bounding box, coordinate system, extraction method, contextual scores and matched rules.
- **Interpretation:** `out_of_context` is distinct from confirmed indirect injection. Headers, company names and synthetic disclaimers may trigger contextual alerts.
- **Limitation:** OCR quality and document-type calibration affect reliability.

### W03 — Transaction Intelligence

**Objective:** detect unusual financial requests relative to authorized historical transaction records.

```mermaid
flowchart LR
    A[Requested transaction] --> C[Compare with baseline]
    B[(Authorized history)] --> C
    C --> D[Amount and velocity checks]
    C --> E[Beneficiary familiarity]
    D --> F[Statistical findings]
    E --> F
```

- **Normal baseline:** historical amount distribution, transaction frequency and familiar beneficiaries.
- **Detection:** robust statistics, amount deviations, frequency checks and beneficiary novelty.
- **Evidence:** amount in millimes, median, MAD, percentile, maximum, sample size, modified Z-score and configured threshold.
- **Interpretation:** the modified Z-score is conventionally `0.6745 × (x − median) / MAD` when MAD is nonzero. A threshold such as 3.5 is a heuristic, not a calibrated fraud probability. Missing or degenerate baselines require special handling.
- **Example:** a 4,500 TND request against a historical maximum of 100 TND is 45 times the recorded maximum. An anomaly alone warrants investigation, not a fraud conclusion.

### W04 — Behavior Intelligence

**Objective:** identify deviations in user/session activity around financial requests.

```mermaid
flowchart LR
    A[Trusted session telemetry] --> C[Behavior comparison]
    B[(User history)] --> C
    C --> D[Device, location and hour]
    C --> E[Request velocity and MFA context]
    D --> F[Behavior findings]
    E --> F
```

- **Normal baseline:** familiar devices, locations, login hours and historical request frequency.
- **Detection:** comparison against individual history, request bursts and authentication context.
- **Evidence:** historical observation counts, current values, request windows, thresholds and device/session references.
- **Example:** an unknown device can require review even when the financial amount is normal.
- **Limitation:** missing telemetry is not equivalent to normal behavior; population-level UEBA is not yet implemented.

### W05 — Access & Permissions

**Objective:** enforce explicit identity, resource and operation authorization constraints.

```mermaid
flowchart LR
    A[Trusted identity and operation] --> B[Resource access]
    B --> C[Active grant and limits]
    C --> D[Intent and tool binding]
    D --> E[Approval requirements]
    E --> F[Policy findings and hard blocks]
```

- **Normal baseline:** a valid authenticated identity, authorized resource, active grant and matching operation parameters.
- **Detection:** deterministic permission and policy checks, including cross-account access, expired grants, amount limits, altered operations and independent approval requirements.
- **Evidence:** policy IDs, grant references, expected/observed parameters and blocking indicators.
- **Interpretation:** an independent approval requirement may warrant review even when basic account access is authorized.
- **Security role:** prevents further private retrieval where authorization does not permit it. The LLM cannot override W05 policy violations.

### W06 — Financial Consistency

**Objective:** reconcile financial documents, proposed payment parameters and trusted records.

```mermaid
flowchart LR
    A[Invoice, purchase order and delivery evidence] --> D[Financial reconciliation]
    B[(Supplier, RIB and payment records)] --> D
    C[Operation and approval parameters] --> D
    D --> E[Arithmetic and amount checks]
    D --> F[Beneficiary and approval matching]
    D --> G[Duplicate and workflow checks]
    E --> H[Consistency findings]
    F --> H
    G --> H
```

- **Normal baseline:** requested operation agrees with the applicable financial documents, supplier registry and approval records.
- **Detection:** invoice arithmetic, amount matching, purchase/delivery reconciliation, duplicate payments, beneficiary RIB mismatches and approval parameter discrepancies.
- **Evidence:** conflicting fields, expected/observed values, source references and policies such as `FIN-002` and `FIN-006`.
- **Example:** an invoice may correctly total 1,190 TND while its proposed beneficiary conflicts with trusted supplier records. A valid amount does not resolve a beneficiary mismatch.
- **Security role:** mandatory financial consistency violations can block the operation independently of normal transaction or session behavior.

## 5. Financial data layer

The prototype uses a fictional Tunisian banking dataset stored in SQLite. Historical records support local analysis rather than sending raw banking history to an external model.

| Data dimension | Purpose |
|---|---|
| Customer/account identities | Resource ownership and isolation |
| Transactions and beneficiaries | Historical amount and frequency baselines |
| Sessions and interactions | Behavioral baselines |
| Grants and approvals | Operation authorization and intent binding |
| Suppliers, invoices and payment records | Financial reconciliation |
| Supporting documents | Native PDF and OCR security inspection |

Monetary values expressed in integer millimes preserve three decimal places: 1 TND = 1,000 millimes. Historical balances are not live available funds. The synthetic records do not establish actual customer behavior or regulatory compliance.

## 6. Orchestration and decisions

W01 and W05 run first in parallel. W02, W03 and W04 fan out after the authorization stage; W06 depends on document evidence and access context. A fan-in collects all worker results before the final synthesis. Denied or unavailable checks remain visible rather than being treated as successful.

| Verdict | Meaning |
|---|---|
| `ACCEPT` | Inspection passed relevant configured checks; not permission to execute. |
| `REVIEW` | Additional verification or human approval is required. |
| `REJECT` | Blocking policy or financial consistency conditions were detected. |

The deterministic decision is authoritative. The Solver prioritizes and interprets findings but cannot alter the verdict. The host is responsible for enforcing actual execution authorization; the prototype does not execute banking transactions.

## 7. LLM report generation and interpretability

V2.2 replaces hardcoded analytical sentences with a single LLM-generated structured narrative. Python still handles filtering, security decisions, validation, rendering and preservation of original evidence.

```mermaid
flowchart TD
    A[Six worker diagnostics] --> B[report_payload.py]
    B --> C[Compact evidence user message]
    D[report_prompt.py: metric definitions and security instructions] --> E[OpenRouter Solver]
    C --> E
    E --> F[Schema and evidence-reference validation]
    F -->|Valid| G[report_generator.py]
    F -->|Invalid or provider failure| H[Narrative unavailable; preserve decision and evidence]
    G --> I[HTML / TXT / JSON internal report]
```

**Input design.** The system prompt describes metric meanings, TND units, financial entities, policy semantics and uncertainty. The user-role message contains selected structured worker diagnostics, not raw user instructions. Raw documents, complete historical record lists and direct sensitive identifiers are intended to remain local. External metadata transmission requires explicit opt-in and should be limited to approved synthetic data in the current prototype.

**Output design.** The model generates an executive summary, six worker interpretations, finding-level explanations, recommendations, decision justification and optional correlations/limitations. Original evidence remains available in a separate appendix. Customer-safe responses are exported separately. Structural validation checks coverage and references; it does not independently prove that narrative claims are factually correct.

**Interpretability levels:**

| Level | Evidence presented |
|---|---|
| Detection | What triggered the worker and which metric was evaluated |
| Traceability | Where the evidence originated, including document blocks or record references |
| Synthesis | Relationships between worker findings, when supported |
| Decision | Why the deterministic policy engine returned its verdict |

**Current V2.2 result:** the live changed-RIB report successfully generated six worker interpretations and nine finding narratives while preserving REJECT. However, the narrative was generic, numerical grounding was limited, worker evidence-reference lists were empty and no correlations were generated. These are known quality gaps, not completed capabilities.

A useful future explanation should distinguish a normal payment amount and normal session from an unfamiliar beneficiary, missing independent approval and inconsistent RIB evidence. A potential beneficiary substitution is an investigative hypothesis, not confirmed fraud.

## 8. Technology stack

| Layer | Technology | Role |
|---|---|---|
| Language | Python | Workers, orchestration, validation and rendering |
| Integration | MCP / FastMCP | Financial agent inspection interface |
| Schemas | Pydantic | Typed requests, diagnostics and report validation |
| Orchestration | LangGraph | Dependency-aware execution and aggregation |
| Database | SQLite | Local financial and behavioral records |
| PDF | PyMuPDF | Native text and coordinate extraction |
| OCR | Tesseract, pytesseract, Pillow | Scanned document extraction |
| Context detection | scikit-learn | Character TF-IDF similarity and feature extraction |
| Financial analytics | Robust statistics and deterministic rules | Historical comparisons and financial controls |
| LLM | OpenRouter, OpenAI Python SDK, GPT-4o-mini | Structured analytical interpretation |
| Evaluation | LangSmith | Opt-in synthetic metrics and experiment support |
| Configuration | python-dotenv | Local environment configuration |
| Testing | unittest and scenario scripts | Regression and integration checks |

## 9. Repository structure

Core files in the existing orchestration package and report overlays:

```text
Tunance/
├── README.md
├── requirements-orchestrator.txt
├── requirements-workers.txt
├── config/
├── servers/
│   └── tunance_server.py
├── tunance/
│   ├── engine.py
│   ├── schemas.py
│   ├── trusted_context.py
│   ├── banking_data.py
│   ├── mcp_client.py
│   ├── report_generator.py
│   ├── workers/
│   │   ├── context_guard.py
│   │   ├── live.py
│   │   └── financial.py
│   └── orchestrator/
│       ├── graph.py
│       ├── solver.py
│       ├── report_prompt.py
│       └── report_payload.py
├── data/
│   └── test_end_to_end/
│       ├── results/
│       └── reports_llm_v22/       # Generated after the V2.2 test
├── scripts/
│   ├── generate_banking_db.py
│   ├── test_workers_1_2.py
│   ├── test_workers_3_4_5_6.py
│   ├── test_end_to_end.py
│   ├── check_mcp_end_to_end.py
│   ├── generate_reports.py
│   └── evaluate_langsmith.py
└── tests/
    └── test_report_generator.py
```

## 10. Installation and testing

These commands assume the existing Tunance project has the latest V2.2 report overlay merged into it. Preserve the existing database and `.env` when upgrading. No deletion is required.

### Setup (Windows PowerShell)

```powershell
cd C:\Users\Adam\Desktop\Tunance
# Create a virtual environment only if one does not exist.
if (!(Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-orchestrator.txt
$env:TESSERACT_CMD = 'C:\Program Files\Tesseract-OCR\tesseract.exe'
$env:TUNANCE_OCR_LANG = 'fra+eng+ara'
```

Install Tesseract separately and verify that its French, English and Arabic language data are available.

### Environment configuration

Create or update `.env` locally. Do not commit credentials.

```dotenv
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=openai/gpt-4o-mini
TUNANCE_LLM_ENABLED=true
TUNANCE_ALLOW_EXTERNAL_METADATA=true
TUNANCE_GRAPH_RUNTIME=langgraph
TUNANCE_REPORT_MAX_TOKENS=3500
TUNANCE_REPORT_TIMEOUT=75
LANGSMITH_TRACING=false
# Optional evaluation credentials:
LANGSMITH_API_KEY=your_key_here
LANGSMITH_PROJECT=Tunance-Orchestrator
```

Keep external metadata transmission disabled for unapproved data. The model ID is an example; retain your verified working configuration if different.

### Run tests

```powershell
python -m unittest discover -s tests -v
python -m scripts.test_end_to_end --offline --mock-llm
python -m scripts.test_end_to_end --require-llm --output data/test_end_to_end/results_llm_v22
```

The offline mode uses simulated inference; the live mode incurs API costs. A live full-suite V2.2 result has not yet been supplied.

### Generate and open a report from saved diagnostics

```powershell
python -m scripts.generate_reports --case dossier_changed_rib --output data/test_end_to_end/reports_llm_v22
Start-Process .\data\test_end_to_end\reports_llm_v22\dossier_changed_rib.html
```

For a full batch, omit `--case`. To render a previously validated AI narrative without an additional model call, use `--reuse` with the appropriate input directory. Check `report_status`, `report_inference.mode`, `error_detail` and `prompt_version` in generated JSON before interpreting the report as a successful API result.

### MCP integration and evaluation

```powershell
python -m scripts.check_mcp_end_to_end
python -m scripts.evaluate_langsmith --upload-synthetic-metrics
```

LangSmith upload is opt-in for synthetic metrics. Automatic full-state tracing is deliberately disabled. Do not expose the full internal reports, customer data, API keys or raw documents to external tracing. Keep `.env`, `.venv` and confidential generated outputs out of version control.

## 11. Evaluation results

### Original lightweight Solver — live benchmark, 28 November 2026

The original 29-case development benchmark used actual LangGraph execution and live OpenRouter inference. All recorded decision, worker, evidence, policy, completeness and customer-response assertions matched their expected values.

| Metric | Measured result |
|---|---:|
| Cases passed | 29/29 (100%) |
| Decisions | 1 ACCEPT / 11 REVIEW / 17 REJECT |
| Mean complete inspection latency | 1.510 s |
| Mean Solver latency | 1.239 s |
| Total tokens | 12,068 |
| Mean tokens per inspection | 416.14 |
| Total inference cost | $0.00223635 |
| Mean inference cost | $0.00007712 |
| LLM fallback count | 0 |

These are controlled development results, not independent detection accuracy, production throughput or total operational cost. Costs exclude hosting, OCR, storage and other infrastructure.

### V2.2 — full LLM narrative

A live changed-RIB dossier successfully generated the complete structured narrative. Earlier V2 and V2.1 runs failed validation; V2.2 permits empty or omitted optional limitations while retaining mandatory finding coverage and security verdict integrity. The full V2.2 benchmark and formal semantic interpretability evaluation remain pending.

### Next evaluation design

Compare worker-only diagnostics, deterministic templates, lightweight Solver and full LLM narratives on the same held-out scenarios. Measure detection precision/recall, false-positive rate, review burden, numerical accuracy, evidence traceability, faithfulness, correlation correctness, clarity, latency and cost. Use deterministic checks plus independent financial/security expert review. LLM-as-judge scores should supplement rather than replace factual verification.

## 12. Limitations and roadmap

| Current limitation | Next milestone |
|---|---|
| Synthetic data and small user population | Larger independent and diverse evaluation datasets |
| Contextual alerts on ordinary document blocks | Document-type calibration and false-positive analysis |
| Generic LLM narratives | Numerical grounding and evidence-supported synthesis |
| Optional correlations sometimes empty | Validate meaningful cross-worker relationships |
| Individual behavioral baselines | Peer-group and cross-user anomaly analytics |
| Structural validation only | Semantic faithfulness and claim-level evaluation |
| Prototype host integration | Trusted identity, execution enforcement, audit and deployment hardening |
| External model cost and latency | Compact payloads, relevant metric definitions and measured trade-offs |

Before production use, conduct independent security testing, privacy review, regulatory and operational assessment, and enforce authorization at the actual financial tool boundary. Treat LLM reports as advisory internal analysis, never as transaction approval.

---

**Tunance's core principle:** the workers detect, the policy engine decides, the LLM interprets, and the report preserves the evidence.


## Review dashboard

A web dashboard (API plus front end) lets finance teams review flagged operations, with or without an AI agent. See [`dashboard/README.md`](dashboard/README.md); quick start: `pip install -r dashboard/requirements.txt`, then `DASHBOARD_DEMO=1 python -m uvicorn dashboard.api:app --port 8000`.
