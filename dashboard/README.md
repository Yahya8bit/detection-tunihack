# Tunance dashboard

Review queue, history and **manual payment entry** on the Tunance engine. The UI is Ilef's dashboard (branch `ilef`:
its CSS, layout and components); the engine is ours: every inspection goes through `assess_security_risk`, the same core
the MCP tool uses.

```
Finance user, no agent:   New payment form --POST /api/manual-->  adapter (channel="manual") --> engine --> verdict
Agent / gateway:          AssessmentRequest --POST /api/inspect--> engine (channel="agent")    --> verdict
                          ALLOW  -> "Send to gateway" (real gateway, signed token)
                          REVIEW -> review queue -> a person approves -> reviewer-signed token -> gateway
                          BLOCK  -> reasons only, no pay path
```

Run: `make dashboard` (http://localhost:8100). Tests: `tests/test_manual_entry.py` (part of `make test`).

- Input is validated server-side (`src/tunance/server/manual.py`); errors come back per field (`422 {"errors": {...}}`) and show inline.
- The RIB check in the form calls `GET /api/validate/rib`, which uses `tn/rib.py` (no duplicated JS logic).
- The decision token and transaction never reach the browser; the dashboard holds them and calls the gateway.
- The reviewer signature is made by the dashboard (`TUNANCE_REVIEWER_KEY`) after a named person approves. Reviewer identity is
  a typed name in this prototype; real deployments need authentication in front of it.
- Not ported from Ilef's branch: her fixture engine and schema, demo scenarios, seed data. Decisions are stored as
  ACCEPT/REJECT internally and shown as ALLOW/BLOCK.
