import base64

from tunance.context import Context
from tunance.contracts import AssessmentRequest, DocumentIn
from tunance.engine.decision import assess
from tunance.modules import document


def corrupt_req():
    d = DocumentIn(doc_id="D-bad", filename="bad.pdf", mime="application/pdf", kind="invoice",
                   bytes_b64=base64.b64encode(b"%PDF-1.7 this is not a pdf").decode())
    return AssessmentRequest(request_id="r", documents=[d])


def test_unparseable_pdf_yields_finding_with_evidence():
    r = document.run(corrupt_req(), Context())
    f = [f for f in r.findings if f.code == "DOC_PARSE_FAILED"]
    assert len(f) == 1 and "D-bad" in f[0].evidence and "bad.pdf" in f[0].evidence
    assert r.error is None and not r.hard_block


def test_parse_failed_is_review_not_block():
    v = assess(corrupt_req())
    assert "DOC_PARSE_FAILED" in [f.code for f in v.findings]
    assert v.decision == "REVIEW" and v.human_review_required


def test_good_docs_still_checked_after_a_bad_one():
    req = corrupt_req()
    req.documents.append(DocumentIn(doc_id="D-ok", filename="ok.txt", mime="text/plain",
                                    text="RIB : 12345678901234567890"))
    codes = [f.code for f in document.run(req, Context()).findings]
    assert "DOC_PARSE_FAILED" in codes and "DOC_RIB_INVALID_KEY" in codes
