import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

from tunance.agents import llm
from tunance.contracts import AssessmentRequest, export_schemas
from tunance.engine.decision import assess
from tunance.tn.iban import iban_from_rib, is_valid_iban_tn
from tunance.tn.matricule import is_valid_mf_format
from tunance.tn.rib import is_valid_rib, make_rib

IBAN = "TN59 1000 6035 1835 9847 8831"
FIX = Path(__file__).parent / "fixtures" / "stub_request.json"


def test_iban_rib_valid():
    assert is_valid_iban_tn(IBAN)
    assert is_valid_rib(IBAN.replace(" ", "")[4:])


def test_iban_rib_invalid():
    assert not is_valid_iban_tn("TN59 1000 6035 1835 9847 8832")
    assert not is_valid_rib("10006035183598478832")
    assert not is_valid_rib("123")


def test_make_rib_roundtrip():
    rib = make_rib("100060351835984788")
    assert is_valid_rib(rib) and is_valid_iban_tn(iban_from_rib(rib))


def test_mf_format():
    assert is_valid_mf_format("0000120/H/P/M/000")
    assert not is_valid_mf_format("0000120/I/P/M/000")  # I not allowed
    assert not is_valid_mf_format("120/H/P/M/000")


def test_contracts_amount_3dp_and_schema(tmp_path):
    req = AssessmentRequest.model_validate_json(FIX.read_text())
    assert req.transaction.amount_tnd == Decimal("1250.500")
    export_schemas(tmp_path)
    assert (tmp_path / "Verdict.json").exists()


def test_empty_verdict_and_spec_view():
    v = assess(AssessmentRequest.model_validate_json(FIX.read_text()))
    d = json.loads(v.model_dump_json())
    assert d["decision"] == "ALLOW" and d["status"] == "legitimate"
    assert d["detected_anomalies"] == [] and d["human_review_required"] is False


def test_llm_offline_fallback_no_network(monkeypatch, tmp_path):
    monkeypatch.setenv("TUNANCE_OFFLINE", "1")
    monkeypatch.setenv("TUNANCE_CACHE_DIR", str(tmp_path))
    assert llm.complete("x", fallback="fb") == "fb"
    assert llm.complete_json("x", fallback={"a": 1}) == {"a": 1}


def test_llm_cache_hit(monkeypatch, tmp_path):
    monkeypatch.setenv("TUNANCE_OFFLINE", "1")
    monkeypatch.setenv("TUNANCE_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("OPENROUTER_MODEL", "m")
    import hashlib
    key = hashlib.sha256(b"m\x00\x00hi").hexdigest()
    (tmp_path / f"{key}.json").write_text('{"text": "cached"}')
    assert llm.complete("hi", fallback="fb") == "cached"


def test_cli_prints_verdict():
    out = subprocess.run([sys.executable, "-m", "tunance.cli", "assess", str(FIX)],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out)["decision"] == "ALLOW"


def test_weights_cover_hardblocks_and_fixture_ribs():
    import yaml

    from tunance.tn.rib import is_valid_rib
    w = yaml.safe_load((Path(__file__).parents[1] / "src/tunance/engine/weights.yaml").read_text())
    assert all(h["code"] in w["codes"] for h in w["hard_blocks"])
    m = json.loads((Path(__file__).parent / "fixtures/master_small.json").read_text())
    assert all(is_valid_rib(s["rib"]) for s in m["suppliers"])
