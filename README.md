# Tunance — security layer for financial AI agents (TuniHack 12.0, Detection)

Inspects a proposed financial operation and returns ALLOW / REVIEW / BLOCK with evidence. See `CLAUDE.md`, `docs/BUILD_PLAN.md`.

    make setup && make test
    make cli FILE=tests/fixtures/stub_request.json

Status: P0 foundations (contracts, tn/ checksums, llm client, stubs). Detectors/engine are stubs.
