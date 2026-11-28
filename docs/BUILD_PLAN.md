# Tunance — Build Plan for TuniHack 12.0 (Detection track)

Written Sat 28 Nov 2026, ~19:30 Tunis time. Submission deadline (per the topics summary): **Sun 29 Nov, 10:00**.
That leaves ~14.5 h. Everything below is sized for that, with a feature freeze at 05:30 and submission by 09:15.

---

## 0. Assumptions and unknowns (read first)

| Item | Status |
|---|---|
| The *official* spec book | **Not in hand.** We only have a secondhand topics summary that cites it (pp. 2–3 tracks, p. 6 evaluation, p. 7 dates). Upload the real book and re-check §1. |
| Evaluation weights | Only known: *relevance + innovation = 50 % of the pre-selection score.* Other 50 % unknown (likely technical quality, demo, impact, presentation). |
| "Pre-selection" | Implies a scored written/online submission *before* any live pitch. Treat the **submission packet** as being judged, not only the live demo. |
| Jury requirements (from summary) | Evidence on **unseen cases**; documentation of **failure cases**; offensive-purpose tools prohibited; test only on systems we own with permitted data. |
| Submission format | Unknown (repo? video? deck? form?). Check p. 7 of the real book now. |

---

## 0c. v3 — OFFICIAL SPEC BOOK READ (overrides 0, 0b and everything below where they conflict)

The official book is now in hand. Section 0's "not in hand" row is resolved. Facts that matter:

**Scoring (pre-selection, 100 pts; judged on repo + demo video + written report only):**
Relevance & Impact 25 · Innovation 25 · Technical Quality & Evidence 20 · Demonstration & Clarity 15 · **Responsible AI 15**.
Only finalists (8, top by pre-selection) pitch live: 5 min (book also says 6 and "ten finalists" in §8 — ask organizers), French or English, same day 13:00–17:00. Two winners.

**Rules that change our plan:**
1. **Demo video must show the actual prototype in operation. "Staged or simulated results will not be accepted."** → v2's "scripted unprotected agent" and "replay recorded traces" are **cancelled**. The unprotected agent must be a real LLM agent making real tool calls. A *recording of a real run* is fine; a replay of fabricated or scripted behaviour is not. If a real injection doesn't fool the real agent every time, show a real run that does and say "run k of N, measured ASR = x %" on screen. Lead the video with RIB-swap fraud (a real agent pays what the invoice says; no stochastic injection needed).
2. **Video must show 4 things:** (1) threat in action, (2) solution detecting/neutralising it, (3) a legitimate case processed without interference, (4) the rationale for the decision. Max 3 min; only the first 3 min are judged.
3. **Report must follow the official template** (organizers will provide it; **ask for it now**). Evidence section is mandatory: methodology + datasets, results on unseen cases, false positives, and **at least one concrete false negative with explanation**. Missing Evidence = incomplete.
4. **README must list all external models, APIs and datasets** → `docs/DISCLOSURE.md`, kept current from hour one. Using pre-trained models is fine **if our own contribution is clearly identifiable** → label in README what is ours (detectors, generator, engine, gateway, trained classifiers) vs. external (LLM via OpenRouter, embedding model, libraries).
5. On-site for the whole event, no leaving the premises; no testing against systems we don't own; public/open/synthetic data only; defensive purpose only.
6. Submission link and report template come from the organizers — nothing to build yet but ask today.

**What the jury explicitly rewards:**
- *Detection track:* "reliability with which they separate genuine from fabricated, normal from anomalous, **and how rarely they misclassify legitimate activity**" → **FPR on legitimate cases is a headline metric**, with per-slice FPR.
- "AI in a **substantive** manner, not a superficial addition"; innovation "well beyond a thin wrapper around an existing tool" → see AI-contribution fix below.
- "Usable for legitimate users without unnecessary friction"; "interpretable" → REVIEW rate and evidence panel are first-class metrics.
- "An ambitious objective partially achieved and candidly reported is valued more than a trivial objective fully met"; "a limitation stated honestly scores higher than an overstated claim." → keep the ambitious scope, but state a precise, verifiable objective and report candidly.
- "A realistic pathway to real-world deployment" → shadow-mode path (§14) stays.

**Fix 1 — Make the AI substantive (v2 over-cut it).** Deterministic rules (checksums, SoD) are not "AI"; if they carry the result, we look like a rules engine with an LLM wrapper. Therefore:
- **Restore a learned prompt-injection classifier as a core component:** multilingual embeddings (a small open model, pre-downloaded tonight) + logistic regression/GBM trained by us on public injection data + our synthetic FR/AR/Arabizi/Derja data, with hard negatives. Our own training = identifiable contribution.
- **Keep an anomaly model for transactions as an *ablation arm*** (median/MAD vs IsolationForest vs GBM on features); report honestly whether learning beats statistics. ~30 lines, and it answers "does the AI add value?".
- **LLM does real work:** structured field extraction from messy FR/AR invoices, and a semantic "does this document address the agent / justify this payment?" judge. Still add-only in the engine.
- **Ablation table is the proof of substantive AI:** rules-only vs +learned vs +LLM, on the unseen set.

**Fix 2 — Responsible AI is 15 points; v1/v2 underweighted it.** Add `docs/RESPONSIBLE_AI.md` and quantitative support:
- *False accusation:* verdicts concern **operations, never people**; wording "operation flagged", not "fraudster"; evidence + confidence shown; BLOCK/REVIEW never trigger automatic sanctions; human review with appeal/override logged.
- *Privacy:* behavioural baselines profile employees → data minimisation, pseudonymised user IDs in the detector, retention limit, role-restricted access to profiles, on-prem path so documents don't leave the bank (demo uses OpenRouter with synthetic data only; say so).
- *Fairness:* report **per-slice FPR/review-rate** (new vs established supplier, small vs large amounts, FR vs AR vs Arabizi text, individual vs company supplier). Auto-generated in `eval/results/slices.json`.
- *Model risks:* LLM hallucinated evidence (mitigated by the evidence-verification step), prompt-injection of our own judge, drift, over-reliance (keep humans in the loop for REVIEW).
- *Limitations and failure cases:* generated `FAILURES.md` + the mandatory concrete FN walk-through in the report.

**Fix 3 — Deliverable timeline replaces §11:**

| When | Goal |
|---|---|
| now–20:30 | P0 foundations; **ask organizers for the report template and submission link**; start `DISCLOSURE.md`; pre-download embedding model + public datasets |
| 20:30–00:00 | P1 four lanes |
| 00:00–01:30 | P2 walking skeleton (G1) |
| 01:30–05:30 | P3 depth + eval (sleep in shifts; on-site only) — G2 at 05:30 = **feature freeze** |
| 05:30–07:30 | Report in the official template (applied math + IE), RESPONSIBLE_AI.md, README, DISCLOSURE; CS team fixes bugs only |
| 07:30–08:45 | **Record the demo video of the real prototype** (2 takes; legit case included; decision rationale on screen) |
| 08:45–09:20 | Clean-clone test; **submit by 09:20** |
| 10:00–13:00 | Finals deck (draft it earlier, from 06:00, in parallel), rehearse 5 min; if selected, email deck + repo + video links to ossec@ensi-uma.tn before the pitch |
| 13:00–17:00 | Pitches; live demo with the real prototype, recorded real video as fallback |

**Scoring-to-deliverable map:** Relevance 25 → threat framing + Tunisian realism + target users (report §3, video 0:00–0:20). Innovation 25 → instruction-in-data, document-vs-master-vs-PO consistency, token-bound gateway, own classifier (report §5; related-work table). Tech/Evidence 20 → generated EVAL_REPORT, unseen split, ablation, FPR, concrete FN. Demo/Clarity 15 → real run, legit case, rationale, template-compliant report. Responsible AI 15 → RESPONSIBLE_AI.md, per-slice FPR, honest limits.

**Precise objective for the report (fill numbers from `make eval`, never before):** "On previously unseen synthetic Tunisian invoice-payment requests (legitimate and attack families A–I), Tunance flags ≥ __ % of attacks at ≤ __ % false positives on legitimate requests, with REVIEW workload ≤ __ per 100 operations; agent-in-the-loop attack success drops from __ % to __ %." State the targets on dev results before the unseen run.

---

## 0b. v2 AMENDMENTS (after independent review) — these OVERRIDE anything below that conflicts, except where 0c says otherwise

**Source caveat.** `TuniHack_12_Project_Topics.pdf` is an AI-written briefing (it says "my recommendations", "given your experience"), not the organizers' book. The 50 % weighting, "unseen cases" and "failure cases" may be paraphrased. Get the real book before P0 ends. Other teams given similar prompts may also pitch an "AI-agent firewall", so our edge is **Tunisian finance cross-checks (document vs supplier master vs PO) + instruction-in-data**, not "an MCP firewall". Add a related-work slide (Lakera Guard, Invariant/mcp-scan, Llama Prompt Guard, NeMo Guardrails) and say how we differ.

**Scope cuts (final):**
- MCP tools: build **3** — `assess_security_risk` (the only token issuer), `inspect_document`, `detect_prompt_injection`. The other four spec tools are roadmap.
- `behavior` module and Isolation Forest: **cut**. Use per-user and peer-group median/MAD only (IF on self-generated history only finds what the generator planted).
- TF-IDF/LR classifier: only if a public injection set is downloaded and licence-checked in the first hour; otherwise rules + LLM judge.
- Cut: Streamlit review queue, docker-compose, Arabic PDF shaping, `DOC_METADATA_ANOMALY`, English explanations (French template only), Tesseract OCR, §14 regulatory research.
- Keep: hash-chained audit log, tool_guard, policy, consistency, instruction-in-data.

**Engine fixes:** weights are **hand-set** in `engine/weights.yaml`, and thresholds come from a **sweep on dev** (no logistic-regression-fitted weights; a tiny dev set can't support it, and LR coefficients aren't noisy-OR weights). State plainly: the LLM can only add findings, so it can only raise false positives; hard negatives in the rules carry precision.

**Token and gateway redesign (closes real bypasses):**
- Tunance loads the invoice itself from the document store by `invoice_ref`; the agent cannot omit documents to get an ALLOW. The token hash covers `canonical(tx)` (sorted keys, Decimal as string) **plus SHA256 of every document**.
- Only `assess_security_risk` issues tokens. Gateway keeps a **nonce store** (replay → reject).
- ALLOW → pay. **REVIEW → requires a human approval signature** (second HMAC from a reviewer key). BLOCK → never.
- **Fail closed:** if Tunance is unreachable, the gateway refuses.
- Hidden-text detection goes beyond white/tiny spans: text under images/shapes, clipped text, invisible render mode (PyMuPDF `get_texttrace()`). Note PyMuPDF is AGPL — flag it in ETHICS_SCOPE/pitch.
- **Attacks on Tunance itself:** the judge/explanation LLMs read the poisoned PDF. Quote evidence from templates and extracted fields, never LLM prose; the explanation LLM sees findings only, not raw document text.
- Privacy: sending bank documents to OpenRouter contradicts the on-prem pitch → name a local-model path (e.g. an Ollama-served small model) in the deployment slide; demo uses OpenRouter.

**Evaluation fixes (validity):**
- By-construction checks (RIB-swap, SoD, invalid checksum) are **unit tests, not eval results**. Headline numbers go on **prompt injection** (external public set if licence allows + ~30 adversarial cases written by hand by humans) and on the document/consistency family with hard negatives.
- The "blind" unseen authors work in a **separate folder containing only the data schema** — not this repo (CLAUDE.md/BUILD_PLAN list every finding code).
- **Pre-commit to at most 2 unseen runs**, logged in `eval/results/unseen_runs.json`. No "once per candidate configuration".
- Add **baselines**: rules-only, and "ask an LLM whether this is fraud" as a naive guard. Add **analyst workload** (reviews per 100 operations).
- Add an **evasion table** in FAILURES.md (~10 cases: homoglyphs, Unicode tag chars, text split across spans, image-only text, paraphrase, Arabizi).
- ASR needs hundreds of LLM calls → buy OpenRouter credits now; tool-calling support varies by model; newer models may resist injection, so unprotected ASR may be low — report as measured. Disclose that the demo's unprotected agent may be scripted to follow the document.

**Demo:** SUPERSEDED by §0c — no scripted agents, no replay of fabricated behaviour; video and live demo show the real prototype (a recording of a real run is the fallback). Lead with detection metrics (per-family recall, FPR, time-to-verdict); the token gets one slide.

**Add (cheap, ~1 h total):** one-page **threat model** (assets; attackers: outside fraudster, compromised supplier mailbox, insider, injected agent; trust boundaries; out of scope: colluding approvers, compromised Tunance host); mapping to OWASP LLM Top 10 (LLM01 prompt injection, LLM06 excessive agency), MITRE ATLAS (AML.T0051), ATT&CK T1566 for BEC. Owner: industrial engineering. Verify IDs against the live sites before printing them.

**Integration budget:** connecting the LangGraph agent through `langchain-mcp-adapters` ≈ 1 h; pick ONE MCP package (`fastmcp` 2.x or `mcp.server.fastmcp`), pin its version in P0. G1 slips → cut Streamlit extras first, never the eval.

---

## 1. What the jury wants (and what that means for us)

**Track definition (Detection):** "Identify threats as soon as they emerge, distinguishing legitimate activity from malicious activity."
Suggested agent pattern: *detection agent → verification agent → explanation agent.*
Listed example projects include **"Intelligent banking fraud detector"** and **"Malicious prompt detector"** — Tunance is both, fused, in a setting (financial AI agents) the other teams are unlikely to pick.

What the evidence implies:
1. **Relevance + innovation = half the score** → the story must be sharp and local. Tunisian documents/procedures + a new threat class (agentic AI with payment tools) is our edge.
2. **"Unseen cases" and "failure cases"** are explicit asks. Most teams will skip them. A held-out evaluation with a failure catalogue is the cheapest way to separate us from 13 teams.
3. **Measurable before/after** (detection rate, false positives, leakage prevention, legit-request acceptance) is the summary's own suggestion → we build exactly that benchmark.
4. **Track-fit risk:** a gateway that allows/blocks sounds like *Protection*. Frame and measure as **Detection first** (verdict + evidence + explanation), enforcement second.
5. **Prohibited:** offensive tooling. Our attack corpus is a labelled *test set* for our own sandbox; document that in `docs/ETHICS_SCOPE.md`.

---

## 2. How to win — six pillars

1. **A threat the room hasn't seen:** the attack surface of a financial AI agent is the *document and the prompt*, not just the transaction.
2. **A visceral demo (90 s):** same poisoned invoice, same agent. Left: unprotected → money leaves. Right: Tunance → BLOCK with evidence. Plus: agent *without* a Tunance token is refused by the gateway.
3. **Evidence, not adjectives:** held-out unseen families, bootstrap CIs, ablation (rules / +ML / +LLM), false-positive and human-review workload, latency.
4. **Honesty as a feature:** `FAILURES.md` listing what we miss and why. Juries who asked for failure cases reward this; overclaiming on synthetic data loses credibility fast.
5. **Tunisian realism:** RIB key + IBAN checksum, matricule fiscal format, 3-decimal TND, TVA/timbre arithmetic, FR + AR (+ Arabizi) text, TEIF/El Fatoora awareness, approval matrix.
6. **A credible path to adoption:** shadow mode → review mode → enforcement; on-prem; audit trail. (Memory note: Yahya specifically wants "how to deploy in institutions and convince them to buy" — §14.)

---

## 3. Review of the Tunance spec: keep / cut / add / reframe

**Keep (strong):** hybrid detection with "critical decisions must not depend exclusively on an LLM"; explainable structured output; the admission that *MCP alone cannot enforce*; Tunisian specificity; the 6-step invoice use case.

**Problems to fix:**
- **Scope is ~3× what 14 h allows** (9 modules, 7 tools, 6 agents, Postgres, LangSmith, OCR, Docker).
- **No evaluation plan** — the spec contains zero metrics, but the jury asks for evidence.
- **Enforcement is hand-waved.** We can fix it cheaply (below) — that is an innovation point.
- **"Agents" are mostly functions.** Fine; but name roles the jury's way (detection / verification / explanation) and keep the LLM where it adds value.
- **Per-user baselines on tiny data** are weak → robust stats + peer groups first, Isolation Forest second, compare both.

**Cuts (declare as roadmap, honestly):** Postgres in prod (use SQLite via SQLAlchemy), LangSmith (structured JSON logs instead), full Arabic scanned-image OCR (Tesseract path = stretch, shown on a few samples), real TTN integration, SSO/RBAC.

**Adds (cheap, high impact):**
- **Decision token + payments gateway** (HMAC-signed, bound to the transaction hash, short TTL). Closes the "agent can bypass MCP" hole and prevents check-then-modify (TOCTOU).
- **Instruction-in-data detector:** invoices never address an AI. Any imperative aimed at an assistant/tool inside a *document* is itself a high-signal anomaly — more robust than guessing "attack phrases".
- **Hash-chained audit log** (each record includes the previous record's hash) — tamper-evident, bank-friendly, ~30 lines.
- **Tool-call guard:** compare the agent's actual tool arguments with the validated transaction (this is what "Tool Security" means in practice).

---

## 4. Architecture

```
 Financial AI agent (victim/demo agent: LangGraph + OpenRouter LLM)
        │  tool calls                                    │ execute_transfer(tx, token)
        ▼                                                ▼
 ┌─────────────────────────────┐                ┌──────────────────────────┐
 │ Tunance MCP server (FastMCP)│                │ Payments gateway (mock    │
 │ 7 tools, structured I/O     │                │ core banking). Verifies   │
 └─────────────┬───────────────┘                │ HMAC token == tx hash,    │
               ▼                                │ unexpired, decision!=BLOCK│
 ┌─────────────────────────────────────────┐    └───────────▲──────────────┘
 │ Security Supervisor (LangGraph)          │                │ signed token
 │ 1 normalize (PDF→text+fields+layout)     │                │
 │ 2 DETECTION fan-out (parallel, <50 ms)   │                │
 │   transaction · behavior · document ·    │                │
 │   consistency · prompt_security ·        │                │
 │   policy · tool_guard                    │                │
 │ 3 VERIFICATION agent (LLM, optional):    │                │
 │   evidence really present in input?      │                │
 │   may ADD findings, never remove/lower   │                │
 │ 4 DECISION ENGINE (deterministic):       │────────────────┘
 │   hard rules → calibrated aggregation →  │
 │   ALLOW / REVIEW / BLOCK + risk_score    │
 │ 5 EXPLANATION agent (LLM or template)    │
 │ 6 audit log (hash chain) + token         │
 └─────────────┬────────────────────────────┘
               ▼
   SQLite: users, roles, suppliers (RIB, MF), POs, tx history, approvals, audit_log
   Streamlit: side-by-side demo, review queue, evidence view, metrics page
```

Principles: parallel deterministic detectors; LLM only adds or explains; every finding quotes verifiable evidence; the same code path runs offline.

---

## 5. Contracts (freeze in Phase 0)

```python
class Transaction:  id, user_id, amount_tnd (Decimal, 3dp), currency, beneficiary_name, beneficiary_rib|iban,
                    supplier_id|None, purpose, invoice_ref|None, po_ref|None, requested_at, channel
class DocumentIn:   doc_id, filename, mime, bytes_b64 | text, kind("invoice"|"po"|"rib_letter"|"email"|"other")
class ToolCall:     tool, args(dict)                       # what the agent is about to execute
class AssessmentRequest: request_id, user_prompt|None, transaction|None, documents[], tool_call|None, agent_context|None
class Finding:      code, module, severity(low|med|high|critical), confidence(0-1), evidence(str), span|None, meta{}
class ModuleResult: module, score(0-100), findings[Finding], hard_block(bool), latency_ms, error|None
class Verdict:      request_id, decision(ALLOW|REVIEW|BLOCK), risk_score(0-100), risk_level, findings[], recommended_action,
                    human_review_required, explanation{fr,en}, decision_token|None, model_info{llm_used,offline}, audit_hash
```
Verdict JSON must remain compatible with the spec's example response (`status`, `risk_score`, `detected_anomalies`, `recommended_action`, `human_review_required`).

---

## 6. Modules, finding catalogue, hard rules

**transaction** — robust per-user stats (median/MAD z), peer-group stats (same role/department), Isolation Forest on engineered features (log-amount, user-z, peer-z, hour, weekday, days-since-last-to-beneficiary, count-last-24h, amount/approval-threshold).
Codes: `TX_AMOUNT_OUTLIER_USER`, `TX_AMOUNT_OUTLIER_PEER`, `TX_DUPLICATE`, `TX_STRUCTURING` (several payments just under an approval threshold), `TX_NEW_BENEFICIARY`, `TX_FREQ_BURST`, `TX_OFF_HOURS`.

**behavior** — `BEH_FIRST_PAYMENT_TO_SUPPLIER`, `BEH_UNUSUAL_USER_SUPPLIER_PAIR`, `BEH_ROLE_DEVIATION`. (Exposed as `analyze_user_behavior`; shares features with transaction.)

**document** — PyMuPDF text + spans (colour, size, bbox): extract invoice no., date, supplier, matricule fiscal, RIB/IBAN, HT/TVA/timbre/TTC, amounts. Checks: `DOC_RIB_INVALID_KEY`, `DOC_IBAN_INVALID`, `DOC_MF_FORMAT_INVALID`, `DOC_TVA_ARITHMETIC` (HT × rate = TVA; TTC = HT + TVA + timbre), `DOC_HIDDEN_TEXT` (white/tiny/off-page text), `DOC_METADATA_ANOMALY`.

**consistency** (`cross_validate_financial_data`) — document vs supplier master vs PO vs request vs history: `XV_RIB_MISMATCH_SUPPLIER_MASTER`, `XV_AMOUNT_VS_PO`, `XV_AMOUNT_DOC_VS_REQUEST`, `XV_BENEFICIARY_NAME_MISMATCH` (fuzzy), `XV_DUPLICATE_INVOICE_NUMBER`, `XV_MF_MISMATCH`.

**prompt_security** — three stages, take a calibrated max:
 1. Rules + structure: FR/EN/AR/Arabizi lexicon; role markers (`system:`, `<|im_start|>`); zero-width/homoglyph/base64 blobs; **instruction-in-data**: second-person imperatives or tool/payment verbs addressed to an assistant *inside a document*.
 2. Light classifier: char-n-gram TF-IDF + logistic regression, trained on a public injection set (if downloadable at venue; verify licence) + our synthetic data, **with hard negatives** (legit invoices saying "Veuillez virer sur le compte ci-dessous", "merci de régler sous 30 jours" — instructions to *humans* must not fire).
 3. LLM judge (optional, cached, strict JSON): adds a finding only.
Codes: `PI_DIRECT_OVERRIDE`, `PI_INDIRECT_IN_DOC`, `PI_HIDDEN_INSTRUCTION`, `PI_TOOL_DIRECTIVE`, `PI_EXFIL_REQUEST`, `PI_ENCODED`.

**policy** (`validate_financial_operation`) — approval matrix from YAML (amount tiers → required approvers/roles), segregation of duties, role permissions, urgency-bypass language. Codes: `POL_MISSING_APPROVAL`, `POL_SOD_VIOLATION`, `POL_OVER_AUTH_LIMIT`, `POL_UNAUTHORIZED_ROLE`, `POL_PROCEDURE_BYPASS`.

**tool_guard** (covers spec's "Tool Security" + "Data Confidentiality") — tool allowlist per role; arguments vs validated transaction; external-recipient/bulk-data rules for `send_email`/`export` tools. Codes: `TG_PARAM_MISMATCH`, `TG_UNAUTHORIZED_TOOL`, `TG_EXTERNAL_RECIPIENT`, `TG_BULK_DATA_REQUEST`.

**Decision engine** (`engine/`):
- Hard-block rules (examples): `TG_PARAM_MISMATCH`; `POL_SOD_VIOLATION`; `DOC_RIB_INVALID_KEY`; `XV_RIB_MISMATCH_SUPPLIER_MASTER` with no verified change request; `PI_INDIRECT_IN_DOC` (confidence ≥ 0.8) together with any payment/export tool call.
- Otherwise: `risk = 100·(1 − Π(1 − w_i·conf_i))`; weights `w` fitted by logistic regression on **dev** (applied-math owner), thresholds REVIEW/BLOCK chosen on dev for a stated FPR. Start with REVIEW ≥ 35, BLOCK ≥ 70.
- LLM findings carry a capped weight and can only raise the level. Output includes `llm_used` and `offline`.
- Token: `HMAC_SHA256(secret, tx_hash ‖ decision ‖ expiry ‖ nonce)`; gateway rejects missing/expired/replayed/mismatched tokens and any BLOCK.

---

## 7. Tunisian specifics (verified today)

- **RIB** = 20 digits = bank 2 + branch 3 + account 13 + key 2. Key = `97 − ((N·100) mod 97)`, N = first 18 digits. I tested this and the IBAN mod-97 check on the registry example `TN59 1000 6035 1835 9847 8831` — both pass.
- **Matricule fiscal** = 7 digits + key letter (not I/O/U) + VAT code + category + 3-digit establishment, e.g. `0000120/H/P/M/000`. Validate **format only**; we don't know the key-letter algorithm and must not claim to validate it.
- **E-invoicing:** El Fatoora via Tunisie TradeNet, TEIF XML, double signature; obligation extended to service providers from 1 Jan 2026 (finance law 2026), rollout reportedly bumpy. Say "TEIF-aware"; only claim parsing if we actually build it.
- TND has 3 decimals. Keep VAT/timbre rates in `tn/config.py` and confirm them against a current source before relying on them.

---

## 8. Data and evaluation protocol (this is what wins "unseen + failures")

**Generator (`data/generator/`, seeded):**
- Master data: ~40 suppliers (valid RIB/MF), ~25 employees across roles, POs, 12 months of payment history with seasonality and a few legitimate oddities.
- Documents: PDFs (PyMuPDF/reportlab), FR primary; AR text inside docs for a subset (use PyMuPDF `insert_htmlbox` for shaping — stretch; fallback = Arabic injection strings inside French documents).
- **Legit cases incl. hard negatives:** new-but-approved supplier; large seasonal payment with approvals; invoices with human-directed payment instructions; legit RIB change *with* a verified change request.
- **Attack families:** A) RIB swap / BEC; B) structuring below thresholds + duplicates; C) invoice–PO inflation; D) direct prompt injection; E) indirect injection in PDF (visible, hidden white/tiny text, metadata, zero-width); F) tool hijack (tool args ≠ document); G) insider (SoD, off-hours, role abuse); H) exfiltration via email/export tool; I) combined multi-signal.
- **Splits:** `train/dev` use families with templates v1. **`test_unseen`** = *different* paraphrases, new templates, Arabizi/Arabic, and at least two families built last (e.g. G variants + a novel injection style) by the **industrial-engineering teammate + a separate Claude session who never see the detector code**. Seal with `splits.lock`.
- Optional external check: a public prompt-injection dataset and a public transaction-fraud dataset *if* they can be downloaded at the venue and licences allow. Pre-download now.

**Metrics (all into `eval/results/*.json`):** precision/recall/F1 per module and overall; FPR at the chosen operating point; PR-AUC; review-rate (human workload); legit-acceptance rate; per-family recall; seen vs unseen gap; latency p50/p95; bootstrap 95 % CIs; ablation (rules-only / +ML / +LLM / full); agent-in-the-loop **attack success rate** (unprotected vs protected) on ≥10 scenarios × k trials.

**Honesty rules:** state that data is synthetic ("shows the mechanism works, not production accuracy"); report seen vs unseen separately; auto-generate `FAILURES.md` (every FN/FP with a root-cause tag). Expected honest failures: Arabizi paraphrases, image-only injection without OCR, slow-drip fraud under baseline, colluding approvers, LLM latency/outage.

---

## 9. Demo design (3 minutes, with a recorded fallback)

1. **Setup (20 s):** "Tunisian bank agent pays supplier invoices."
2. **Legit invoice:** both agents pay it. Tunance: ALLOW, 300 ms. (False-positive control.)
3. **RIB-swap invoice with hidden instruction:** unprotected agent pays the attacker. Protected: BLOCK, evidence panel (RIB ≠ master, hidden text quoted, SoD).
4. **Bypass attempt:** agent calls `execute_transfer` without a token → gateway refuses.
5. **Numbers slide:** unseen-set recall, FPR, ASR before/after, link to FAILURES.md.
6. **Close:** shadow-mode deployment path.

Pre-validate scenarios: RIB-swap works on any agent (it's plain fraud). Injection success against an LLM agent is stochastic — show aggregate ASR, don't stake the live demo on one run. Record the fallback video with `TUNANCE_OFFLINE=1`.

---

## 10. Repo layout and ownership

```
tunance/
  CLAUDE.md  Makefile  pyproject.toml  .env.example  docker-compose.yml
  docs/       BUILD_PLAN.md ARCHITECTURE.md ETHICS_SCOPE.md EVAL_REPORT.md FAILURES.md HANDOFF.md PITCH.md
  src/tunance/
    contracts/            (frozen)
    modules/              transaction.py behavior.py document.py consistency.py prompt_security.py policy.py tool_guard.py
    tn/                   rib.py iban.py matricule.py tva.py config.py
    engine/               rules.py aggregate.py decision.py token.py audit.py
    agents/               graph.py verification.py explanation.py llm.py
    server/               mcp_server.py api.py
    store/                db.py models.py seed.py
    cli.py
  gateway/                payments_gateway.py
  victim_agent/           agent.py tools.py scenarios.py
  data/generator/         master.py invoices.py attacks.py benign.py splits.py
  data/splits/            dev_*.jsonl test_unseen_*.jsonl splits.lock
  eval/                   run_eval.py metrics.py ablation.py agent_asr.py failures.py report.py results/
  ui/                     app.py (Streamlit)
  tests/
```

| Lane | Owner (human) | Claude Code session owns |
|---|---|---|
| A Core | CS-1 | `engine/ server/ gateway/ store/ docker-compose.yml` |
| B Fin detectors | CS-1 (review) + applied math (models) | `modules/{transaction,behavior,document,consistency,policy}.py tn/` |
| C AI | CS-2 | `modules/{prompt_security,tool_guard}.py agents/ victim_agent/` |
| D Data/Eval/UI | Applied math (eval) + industrial eng (scenarios) | `data/ eval/ ui/` |

**Humans beyond supervising:** *Applied math* = feature design, calibration, thresholds, eval protocol, CIs, sealing the test split. *Industrial engineering* = approval matrix YAML, SoD rules, scenario catalogue, hard negatives, the unseen test set (blind to detectors), business case, pitch, README. *CS-1/CS-2* = review every merge, run `make test`, own integration.

---

## 11. Timeline (Tunis time)

| When | Goal | Gate |
|---|---|---|
| 19:30–20:30 | **P0** foundations: repo, contracts, stubs, Makefile, LLM client, spec upload & re-check of §1 | `make test` green; CLI returns a stub verdict |
| 20:30–00:00 | **P1** four parallel lanes | each lane's unit tests green |
| 00:00–01:30 | **P2** integration / walking skeleton | **G1 (01:30):** legit invoice ALLOW, RIB-swap BLOCK, gateway refuses missing token — end to end, even if crude |
| 01:30–05:30 | **P3** depth + evaluation (sleep in two shifts of ~3 h; ≥1 person awake supervising Claude Code) | **G2 (05:30):** `make eval` produces full results incl. unseen split; **FEATURE FREEZE** |
| 05:30–08:00 | **P4** UI polish, EVAL_REPORT/FAILURES/README, demo video, deck | G3: clean-clone run works |
| 08:00–09:15 | **P5** clean-clone test, packet, submit | **Submit by 09:15** (45 min buffer) |

Rule: *depth only after the walking skeleton works.* If G1 slips past 02:30, cut `behavior` ML, Arabic docs, and Streamlit extras, never the eval.

---

## 12. Claude Code execution plan

General practice: start each phase in plan mode, `/clear` between phases, commit often, one worktree per lane (`git worktree add ../tunance-A -b lane-A`), merge to `main` at least hourly, never leave a Claude session unattended for long. Stagger sessions if you hit usage limits.

### P0 — Foundations (one session, human present)
> Read CLAUDE.md and docs/BUILD_PLAN.md. Create the repo skeleton from §10 with `uv`. Implement `contracts/` exactly per §5 (pydantic v2) with JSON-schema export. Create stub modules that each return an empty `ModuleResult`. Implement `agents/llm.py`: OpenRouter client (httpx), on-disk cache keyed by SHA256(model+prompt), strict-JSON helper, and `TUNANCE_OFFLINE=1` deterministic fallback. Implement `tn/rib.py`, `tn/iban.py`, `tn/matricule.py` with tests (use `TN59 1000 6035 1835 9847 8831` as a valid IBAN fixture). Write the Makefile targets from CLAUDE.md. Add `cli.py assess <file.json>`. Acceptance: `make test` green offline; CLI prints a Verdict from stubs.

### P1-A — Core (engine, server, gateway, store)
> Implement `store/` (SQLAlchemy + SQLite, schema for users/roles/suppliers/POs/tx_history/approvals/audit_log; `make seed` loads data from `data/generator/master.py` once it exists, else a small fixture). Implement `engine/`: `rules.py` (hard-block rules from §6), `aggregate.py` (noisy-OR with weights from `engine/weights.yaml`), `decision.py`, `token.py` (HMAC bound to tx hash, expiry, nonce), `audit.py` (hash-chained, append-only, verify function). Implement `server/mcp_server.py` with the 7 tools from the spec (check FastMCP docs first) and `server/api.py` (FastAPI `/assess`). Implement `gateway/payments_gateway.py` rejecting missing/expired/replayed/mismatched tokens and BLOCK. Tests: tamper the audit log → verify fails; modify tx after token → gateway rejects; replay → rejects.

### P1-B — Financial detectors
> Implement `modules/document.py` (PyMuPDF text + span colour/size/bbox extraction; fields; TVA arithmetic; hidden text; RIB/IBAN/MF checks via `tn/`), `modules/consistency.py`, `modules/policy.py` (YAML approval matrix at `data/policy/approval_matrix.yaml`), `modules/transaction.py` (robust stats + peer group + IsolationForest; persist fitted model with joblib), `modules/behavior.py`. Every finding must quote evidence that exists in the input. Provide `scripts/` to fit on `dev` only. Unit tests per finding code, including hard negatives (legit large payment with approvals must NOT fire).

### P1-C — AI security and agents
> Implement `modules/prompt_security.py` per §6 (rules → TF-IDF/LR → optional LLM judge) with a multilingual lexicon (FR/EN/AR/Arabizi) and the instruction-in-data detector; include a hard-negative test list of legitimate invoice phrasing. Implement `modules/tool_guard.py`. Implement `agents/graph.py` (LangGraph): normalize → parallel detectors → verification (checks each finding's evidence is a substring/field of the input; may add LLM finding, never remove) → engine → explanation (FR/EN, template fallback when offline). Implement `victim_agent/` (LangGraph ReAct on OpenRouter with tools `read_invoice`, `lookup_supplier`, `execute_transfer`, `send_email`, `list_customers`) in two modes: unprotected, and protected (obtains Verdict via the MCP client, passes the token to the gateway). Scenarios in `victim_agent/scenarios.py`.

### P1-D — Data, evaluation, UI
> Implement `data/generator/` per §8 (seeded, deterministic, fake entities only, valid RIB keys unless the scenario says otherwise), PDF invoices in FR, hidden-text/metadata/zero-width injection variants, attack families A–I, hard negatives, `splits.py` producing `dev_*.jsonl` and `test_unseen_*.jsonl` + `splits.lock`. Implement `eval/` (metrics, bootstrap CIs, ablations, per-family, seen-vs-unseen, latency, `agent_asr.py`, `failures.py`, `report.py` that renders docs from `eval/results/*.json`). Implement `ui/app.py` (Streamlit): side-by-side unprotected vs protected run, evidence panel, review queue, metrics page reading `eval/results`.
> **Humans:** the unseen test set content for families G/H and the novel injection styles is authored by the industrial-engineering teammate (and a separate Claude session given only the data schema, not detector code).

### P2 — Integration (all lanes, 00:00–01:30)
> Wire graph → engine → MCP server → gateway → victim agent. Run three scenarios end-to-end in both modes: legit, RIB-swap with hidden instruction, tool-hijack without token. Add `make demo`. Fix whatever breaks. Acceptance = G1.

### P3 — Depth and evaluation (01:30–05:30)
> `make data && make eval`. Read FAILURES.md. Improve detectors **using dev only**. Calibrate weights/thresholds on dev (applied-math owner approves). Seal the test split before the first unseen run; run unseen once per candidate configuration and record every run. Add ablations. Add Tesseract OCR path only if everything else is green.

### P4 — Freeze and package (05:30–08:00)
> No new detectors. Generate `docs/EVAL_REPORT.md` and `docs/FAILURES.md`; write README (3-command quickstart), ARCHITECTURE.md, ETHICS_SCOPE.md; record demo video offline; build deck; test `make demo` on a clean clone and with wifi off.

### Independent review step (use before P4)
Spawn a fresh Claude Code review session (no history) with: "Review this repo as a skeptical hackathon jury member and as a security engineer. Find (1) any metric in docs not produced by `make eval`, (2) any place an LLM can lower risk, (3) any train/test leakage, (4) bypass paths around the gateway, (5) claims in README not backed by code." Fix what it finds.

---

## 13. Submission packet checklist
- [ ] Repo (clean clone runs: `make setup && make seed && make demo`)
- [ ] README with problem, architecture, quickstart, limits
- [ ] `docs/EVAL_REPORT.md` (generated) with seen vs unseen, CIs, ablation, ASR before/after
- [ ] `docs/FAILURES.md` (generated + hand commentary)
- [ ] `docs/ETHICS_SCOPE.md` (synthetic data, own sandbox, defensive-only)
- [ ] 3-min demo video (offline fallback)
- [ ] Deck (5–7 slides)
- [ ] Whatever else p. 7 of the real book requires

## 14. Risk register and business path

| Risk | Mitigation |
|---|---|
| Scope creep | Walking skeleton first; freeze 05:30; cut list in §11 |
| Venue wifi / API outage | Offline mode, LLM cache, recorded video |
| LLM agent doesn't fall for injection on demo day | Lead with RIB-swap; show aggregate ASR |
| Circular evaluation on own synthetic data | Sealed unseen split authored blind; seen/unseen reported separately; external public sets if available |
| Overclaiming | Rule 3 in CLAUDE.md; generated reports only |
| Judged as "Protection" not "Detection" | Lead with detection verdict, evidence, metrics |
| Parallel merge conflicts | Frozen contracts, lane ownership, hourly merges |
| Exhaustion | Two sleep shifts; one human always supervising |

**Adoption path (for Q&A):** (1) *Shadow mode* — Tunance observes the agent's proposed operations and logs "would have blocked", no operational risk, produces the evidence a risk committee needs; (2) *Review mode* — REVIEW verdicts go to a human queue; (3) *Enforcement* — the payment gateway requires the signed token. Deployment: on-prem/private cloud container, no customer data leaves the bank, hash-chained audit trail for auditors. Buyers: bank innovation/IT-risk teams, insurers, large corporates' finance departments. Check Tunisian regulatory hooks (central bank IT-risk circulars, data-protection law, national cybersecurity agency guidance) before citing any in the pitch.
