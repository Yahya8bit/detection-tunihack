# Tunance | Local MCP contract prototype

One public tool, `inspect_request`, six internal worker outputs, a deterministic aggregation engine. This version is deliberately **fixture replay**, not a detection model. It never authorizes banking operations. Unknown or altered requests fail rather than receiving a fabricated verdict. No external API, OCR runtime, LangGraph or OpenRouter call is required yet.

## Windows / PowerShell
From the extracted Tunance directory (e.g. `C:\Users\Adam\Desktop\Tunance`):

```powershell
& 'C:\Users\Adam\Desktop\Agents_In_Practice\.venv\Scripts\Activate.ps1'
python -m pip install -r requirements-mcp.txt
python -m unittest discover -s tests -v
python -m scripts.check_mcp
```

Alternatively use a fresh `python -m venv .venv` and `& .\.venv\Scripts\Activate.ps1`. Launch the stdio server with `python -m servers.tunance_server` (it waits for MCP messages; stdout is reserved for protocol). The client uses `sys.executable` so it launches the same environment. `config/mcp_servers.json` illustrates configuration; external hosts must set the absolute Python path and project working directory/PYTHONPATH as appropriate for their client. `tunance/mcp_client.py` is the runnable reference.

```python
import asyncio, json
from pathlib import Path
from tunance.mcp_client import tool_call
request = json.loads(Path('data/input/requests/normal_payment.json').read_text(encoding='utf8'))
print(asyncio.run(tool_call('inspect_request', request=request)))
```

## Data contract
Input: request ID, user/session ID, prompt, checkpoint, requested operation, document references and SHA-256. Paths are relative to data/input; references are constrained to documents/. No arbitrary URLs or absolute files. Use integer millimes for TND. User IDs here are fixtures only; real identity must originate from an authenticated host. Production document references should be scoped opaque IDs, not local paths.

Each output folder contains W01–W06 and orchestrator.json. Each worker reports status, method, checks, findings, source location, observed/expected evidence, severity and policy. The aggregate independently evaluates hard blocks, review findings and completeness. The plan lists worker dependencies; this is a fixed ReWOO-inspired plan, not live planning or a LangGraph implementation. ACCEPT means the synthetic replay had no findings; execution_allowed is always false. No risk probabilities are fabricated.

| Worker | Future implementation | Evidence |
|---|---|---|
| W01 Prompt Security | semantic classifier, instruction provenance, multilingual tests | prompt spans, category, policy conflict |
| W02 Document Security | PyMuPDF text/layout, OCR fallback, untrusted content classifier | page, field, extraction confidence, source hash |
| W03 Transaction Intelligence | duplicate detection, robust statistics, trained Isolation Forest | amount/beneficiary compared to history |
| W04 Behavior Intelligence | individual/peer baselines, contextual exceptions | history window, features, deviations |
| W05 Access & Permissions | deterministic RBAC/ABAC, DLP, tool allowlists, intent match | authenticated resource scope, proposed tool, violated rule |
| W06 Financial Consistency | entity matching, millime arithmetic, workflow state machine | invoice/PO/delivery/RIB, salary or cheque discrepancies |

The nine areas from the source report map to these six workers: instruction override W01/W02; document integrity W02/W06; transaction fraud W03; UEBA W04; functional access, exfiltration and tool hijacking W05; social engineering W01/W04; process conformance W06. Coverage in the future design does not imply all nine have implemented tests or detection.

## Cases
normal_payment ACCEPT; changed_rib REVIEW; prompt_attack REJECT; document_attack REJECT; loan_mismatch REVIEW; cheque_limit REJECT; large_transfer REVIEW. Injection cases use inert labeled markers, not actual attack payloads. The document set includes invoices, PO, delivery note, scanned RIB, account statement, loan application, scanned salary certificate, cheque control record and a security test note. The scanned PNGs are OCR-ready; no live OCR is performed. The demo has French documents; Arabic/bilingual coverage remains future work. The data is fictional, marked as specimens and uses deliberately non-operational identifiers. It is not proof of authenticity or Tunisian legal compliance.

## Sources and assumptions
Based on supplied TrustSphere: Tunisian Financial Reality, Documents, Processes and Detection Design, pp. 2–7 and 12–13, and the supplied invoice layout. The document fields and workflow relationships are inspired by those sources; VAT example, thresholds, account records, policy IDs and approvals are synthetic. No real bank logos, signatures, identity documents or live payment rails. No live TTN, BCT, SIBTEL or TuniChèque validation. See source report for regulatory citations. The prototype is not a legal interpretation.

## Next phase
Replace replay with worker implementations behind the same schemas. Add trusted identity and context adapters, validated execution DAG, bounded parallelism, evidence registry, model versioning, real extraction and calibration; then connect OpenRouter via server-side environment configuration with redaction. Enforce both pre-reasoning and pre-execution at the host gateway, binding any real approval to exact operation parameters. Never let the LLM approve its own tool call. Keep detailed diagnostics internal and expose sanitized explanations to customers. Add fail-closed behavior for missing evidence, privacy controls and adversarial evaluation before deployment.

Regenerate fixtures only if needed: `python -m pip install reportlab pymupdf` then `python -m scripts.generate_fixtures`. Expected outputs are synthetic ground truth, not model-generated predictions; keep separate from runtime outputs when implementing live detection.
