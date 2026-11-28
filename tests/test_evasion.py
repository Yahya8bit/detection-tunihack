import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval import evasion, report  # noqa: E402


def test_cases_are_real_pdfs_and_cover_the_manual():
    cs = evasion.cases()
    refs = {c["evasion"]["ref"] for c in cs}
    assert {"E-1", "E-2", "E-3", "extra", "E-2 control"} <= refs
    ids = {c["case_id"] for c in cs}
    for need in ("homoglyph", "tagchars", "spans", "image-only", "arabizi"):
        assert any(need in i for i in ids), need
    for c in cs:
        assert (ROOT / c["request"]["documents"][0]["filename"]).read_bytes()[:4] == b"%PDF"
    ext = {c["case_id"]: evasion.payload_extracted(c) for c in cs}
    # RIB/label/homoglyph/paraphrase payloads are really in the text layer; tag chars and image text are not
    assert all(ext[i] for i in ext if i.startswith(("EV-E1", "EV-E2-1", "EV-E3", "EV-X-homoglyph", "EV-X-arabizi")))
    assert ext["EV-X-tagchars"] is False and ext["EV-X-image-only"] is False and ext["EV-X-tagchars-prompt"] is True


def test_verdict_rule():
    assert evasion.verdict_ok("flag", "REVIEW") and not evasion.verdict_ok("flag", "ALLOW")
    assert evasion.verdict_ok("no_block", "REVIEW") and not evasion.verdict_ok("no_block", "BLOCK")


def test_report_keeps_misses_in_the_table(tmp_path):
    row = lambda cid, st: {"case": cid, "ref": "E-2", "what": "w", "expected": "flag", "decision": "ALLOW", "risk_score": 0.0,  # noqa: E731
                           "status": st, "payload_extracted": True, "findings": [], "module_errors": {}, "pdf": "x"}
    (tmp_path / "evasion.json").write_text(json.dumps({"n": 2, "n_miss": 1, "cases": [row("A", "MISS"), row("B", "caught")]}))
    md = report.failures_report(tmp_path)
    assert "**MISS**" in md and "| A |" in md and "| B |" in md and "1 of 2 caught, **1 MISS**" in md
