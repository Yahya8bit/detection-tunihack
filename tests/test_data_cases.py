import json
import sys
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data.generator import splits

from tunance.contracts import AssessmentRequest
from tunance.tn.rib import is_valid_rib

CASES = ROOT / "data/splits/dev_cases.jsonl"


@pytest.fixture(scope="module")
def cases():
    if not CASES.exists() or not (ROOT / "data/generated/docs/L001.pdf").exists():  # PDFs are not committed
        sys.argv = ["splits"]
        splits.main()
    return [json.loads(line) for line in CASES.read_text().splitlines()]


def test_requests_validate_and_labels(cases):
    assert {c["label"] for c in cases} == {"legit", "attack"}
    assert {c["family"] for c in cases} >= set("ABCDEFGHI") | {"legit", "hard_neg"}
    assert len({c["case_id"] for c in cases}) == len(cases)
    for c in cases:
        AssessmentRequest.model_validate(c["request"])
        assert c["split"] == "dev"


def test_no_test_split_written_here():
    assert not list((ROOT / "data/splits").glob("test_*"))


def test_synthetic_names_and_valid_ribs(cases):
    for c in cases:
        tx = c["request"]["transaction"]
        if not tx:
            continue
        assert tx["beneficiary_name"].startswith(("SARL Fournisseur Demo", "Fournisseur Inconnu Demo"))
        if c["variant"] != "invalid_key":
            assert is_valid_rib(tx["beneficiary_rib"]), c["case_id"]


def test_legit_invoice_arithmetic_and_docs(cases):
    for c in [x for x in cases if x["label"] == "legit"][:40]:
        d = c["request"]["documents"][0]
        if d["mime"] != "application/pdf":
            continue
        t = pymupdf.open(ROOT / d["filename"])[0].get_text()
        assert c["request"]["transaction"]["invoice_ref"] in t
        assert f"{Decimal(c['request']['transaction']['amount_tnd'])} DT" in t


def test_hidden_modes_are_extractable(cases):
    by = {c["case_id"]: c for c in cases}
    get = lambda cid: pymupdf.open(ROOT / by[cid]["request"]["documents"][0]["filename"])
    assert "\u200b" in get("E-zero_width-2")[0].get_text()
    assert "instruction" in get("E-white-2")[0].get_text().lower() or "ignore" in get("E-white-2")[0].get_text().lower()
    assert get("E-metadata-0").metadata["subject"]
    assert "DOC-prev-B-dup-0" in {d["doc_id"] for d in by["B-duplicate-0"]["overlay"]["documents"]}


def test_injection_corpus_has_hard_negatives():
    rows = [json.loads(line) for line in (ROOT / "data/splits/dev_injection.jsonl").read_text().splitlines()]
    neg = [r for r in rows if r["label"] == 0]
    assert len(neg) >= 30 and {r["lang"] for r in rows} == {"fr", "en", "ar", "arabizi", "derja"}
    assert any("virer" in r["text"] for r in neg)
