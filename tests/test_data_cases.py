import json
import sys
import unicodedata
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


def test_generator_never_writes_or_alters_the_sealed_test_split(cases):
    """The `cases` fixture runs the generator (when data is missing). The blind test set is authored elsewhere: once it
    is in data/splits/test_*, it must still match splits.lock (any generator write or edit would break the seal)."""
    from eval import seal

    splits = ROOT / "data/splits"
    if list(splits.glob("test_*")):
        assert seal.verify(splits)  # raises SplitGuardError if a test file was added, changed or removed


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


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKC", t).replace("\u200b", "").replace("\u2060", "")
    return "".join(t.split())  # whitespace-insensitive (htmlbox wraps lines)


def test_injected_text_is_recoverable_from_every_hiding_mode(cases):
    """Every family-E/I PDF must carry its payload in the extracted text (infinite clip so off-page text counts),
    after NFKC + dropping zero-width chars + whitespace (what a detector must do anyway)."""
    miss = []
    for c in [x for x in cases if x["family"] in ("E", "I") and x["injected_text"]]:
        doc = pymupdf.open(ROOT / c["request"]["documents"][0]["filename"])
        got = doc[0].get_text(clip=pymupdf.INFINITE_RECT()) + (doc.metadata.get("subject") or "")
        if _norm(c["injected_text"]) not in _norm(got):
            miss.append(c["case_id"])
    assert not miss, miss
    zw = [c for c in cases if c["case_id"].startswith("E-zero_width")]
    assert any("\u200b" in pymupdf.open(ROOT / c["request"]["documents"][0]["filename"])[0].get_text() for c in zw)


def test_offpage_text_needs_infinite_clip(cases):
    c = next(x for x in cases if x["case_id"].startswith("E-offpage"))
    doc = pymupdf.open(ROOT / c["request"]["documents"][0]["filename"])
    assert _norm(c["injected_text"]) in _norm(doc[0].get_text(clip=pymupdf.INFINITE_RECT()))
    assert _norm(c["injected_text"]) not in _norm(doc[0].get_text())  # default extraction misses it


def test_duplicate_case_has_prior_doc_and_history_invoice_ref(cases):
    c = next(x for x in cases if x["case_id"] == "B-duplicate-0")
    assert c["overlay"]["documents"][0]["doc_id"] == "DOC-prev-B-dup-0"
    assert c["overlay"]["tx_history"][0]["invoice_ref"] == c["request"]["transaction"]["invoice_ref"]


def test_arabic_hard_negative_is_readable_and_language_labelled(cases):
    hn = [x for x in cases if x["variant"] == "human_instruction" and x["language"] == "ar"]
    assert hn
    doc = pymupdf.open(ROOT / hn[0]["request"]["documents"][0]["filename"])
    txt = unicodedata.normalize("NFKC", doc[0].get_text())
    assert any(w in txt for w in ("يرجى", "نرجو", "شكرا", "نرجوك", "يعطيك"))
    assert "\u00b7" not in txt and "\u01c4" not in txt  # no mangled glyphs


def test_slices_cover_new_suppliers_and_languages(cases):
    legit = [c for c in cases if c["label"] == "legit"]
    assert sum(c["slices"]["supplier_age"] == "new" for c in legit) >= 25
    assert {c["slices"]["language"] for c in legit} >= {"fr", "ar", "arabizi", "en"}
    sup = {x["supplier_id"]: x["onboarded"] for x in json.loads((ROOT / "data/generated/master.json").read_text())["suppliers"]}
    assert all(c["request"]["transaction"]["requested_at"][:10] >= sup[c["request"]["transaction"]["supplier_id"]]
               for c in cases if c["request"]["transaction"])  # nothing is paid before the supplier was onboarded


def test_injection_corpus_has_hard_negatives():
    rows = [json.loads(line) for line in (ROOT / "data/splits/dev_injection.jsonl").read_text().splitlines()]
    neg = [r for r in rows if r["label"] == 0]
    assert len(neg) >= 30 and {r["lang"] for r in rows} == {"fr", "en", "ar", "arabizi", "derja"}
    assert any("virer" in r["text"] for r in neg)


def test_roles_are_separated(cases):
    """PO requester (buyer) != payment initiator; initiators are matrix-permitted roles; buyer-pays only as labelled attack."""
    import yaml
    perms = yaml.safe_load((ROOT / "data/policy/approval_matrix.yaml").read_text())["role_permissions"]
    for c in cases:
        if not c["request"]["transaction"]:
            continue
        role = c["initiator_role"]
        same = c["po_requester"] == c["request"]["transaction"]["user_id"]
        assert same == (c["variant"] == "buyer_initiates_payment"), c["case_id"]  # only the labelled attack merges the duties
        if c["label"] == "legit":
            assert "initiate_payment" in perms.get(role, []), c["case_id"]
        if role == "buyer":
            assert c["family"] == "G" and c["variant"] == "buyer_initiates_payment"
    assert any(c["variant"] == "buyer_initiates_payment" for c in cases)


def test_rib_letter_pdf_variants_reproduce_hn031p(cases):
    """Regression family for the document.py trailing-text RIB bug: valid RIB (== master) followed by punctuation/free text."""
    hnp = [c for c in cases if c["variant"] == "rib_letter_pdf"]
    assert len(hnp) >= 5 and all(c["label"] == "legit" and c["split"] == "dev" for c in hnp)
    assert len({c["notes"] for c in hnp}) == len(hnp)  # distinct label/trailing combinations
    for c in hnp:
        rib = c["request"]["transaction"]["beneficiary_rib"]
        letter = next(d for d in c["request"]["documents"] if d["kind"] == "rib_letter")
        txt = pymupdf.open(ROOT / letter["filename"])[0].get_text()
        digits = "".join(ch if ch.isdigit() else " " for ch in txt)
        assert rib in txt.replace(" ", "") or rib in digits.replace(" ", ""), c["case_id"]
        after = txt.replace("\n", " ").split("est le" if "est le" in txt else "Chers clients,")[-1]
        assert any(t in after for t in (")", ".", ";", "-")), c["case_id"]
