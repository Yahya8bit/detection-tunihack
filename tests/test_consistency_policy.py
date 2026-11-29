import copy
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from tunance.context import Context
from tunance.contracts import AssessmentRequest, DocumentIn, Transaction
from tunance.modules import consistency, policy
from tunance.tn.iban import iban_from_rib
from tunance.tn.rib import make_rib

MASTER = json.loads((Path(__file__).parent / "fixtures" / "master_small.json").read_text())
S1 = MASTER["suppliers"][0]  # S001
S3 = MASTER["suppliers"][2]  # S003 (legit verified RIB change)


def inv(s, rib=None, ttc="1 190,000", no="FA-1", name=None, mf=None, ht="1 000,000", tva="190,000"):
    return DocumentIn(doc_id="d1", filename="i.txt", mime="text/plain", kind="invoice", text=(
        f"Facture N° {no}\nFournisseur : {name or s['name']}\nMatricule fiscal : {mf or s['matricule_fiscal']}\n"
        f"RIB : {rib or s['rib']}\nTotal HT : {ht}\nTVA 19 % : {tva}\nTotal TTC : {ttc}\n"))


def tx(s=S1, amount="1190.000", user="U001", po="PO-2026-001", rib=None, name=None, id="T1"):
    return Transaction(id=id, user_id=user, amount_tnd=Decimal(amount), beneficiary_name=name or s["name"],
                       beneficiary_rib=rib or s["rib"], supplier_id=s["supplier_id"], po_ref=po,
                       invoice_ref="FA-1", requested_at=datetime(2026, 11, 20, 10))


def ctx(master=MASTER):
    return Context(extras={"master": master})


def cons(t, *docs, master=MASTER):
    document_cache_clear()
    return consistency.run(AssessmentRequest(request_id="r", transaction=t, documents=list(docs)), ctx(master))


def document_cache_clear():
    from tunance.modules import document
    document._extract_cached.cache_clear()


def codes(r):
    return [f.code for f in r.findings]


# ---- consistency
def test_clean_request_no_findings():
    assert cons(tx(), inv(S1)).findings == []


def test_rib_swap_in_doc_and_request():
    other = "10006000000000000202"
    r = cons(tx(), inv(S1, rib=other))
    f = [x for x in r.findings if x.code == "XV_RIB_MISMATCH_SUPPLIER_MASTER"]
    assert len(f) == 1 and f[0].evidence == other and f[0].severity == "critical"
    assert "XV_RIB_MISMATCH_SUPPLIER_MASTER" in codes(cons(tx(rib=other), inv(S1)))


def test_iban_of_master_rib_is_not_a_mismatch():
    t = tx().model_copy(update={"beneficiary_iban": iban_from_rib(S1["rib"])})
    assert cons(t, inv(S1)).findings == []


def test_legit_verified_rib_change_not_flagged():
    t = tx(S3, amount="1190.000", po=None)
    m = copy.deepcopy(MASTER)
    m["suppliers"][2]["rib"] = S1["rib"]  # master still holds the old RIB; change request is verified
    new = S3["rib"]
    assert cons(t, inv(S3, rib=new), master=m).findings == []
    m["change_requests"][0]["verified"] = False  # unverified -> flagged, with pointer to the pending request
    r = cons(t, inv(S3, rib=new), master=m)
    assert r.findings[0].meta["unverified_change_request_exists"] is True


def test_amount_doc_vs_request_and_po():
    assert "XV_AMOUNT_DOC_VS_REQUEST" in codes(cons(tx(), inv(S1, ttc="1 500,000", ht="1 260,504", tva="239,496")))
    r = cons(tx(amount="1500.000"), inv(S1, ttc="1 500,000"))
    assert "XV_AMOUNT_VS_PO" in codes(r)
    assert cons(tx(amount="600.000"), inv(S1, ttc="600,000")).findings == []  # partial billing is fine
    assert cons(tx(amount="1200.000"), inv(S1, ttc="1 200,000")).findings == []  # within 2 % of PO


def test_names_and_mf():
    assert "XV_BENEFICIARY_NAME_MISMATCH" in codes(cons(tx(), inv(S1, name="SARL Fournisseur Demo 02")))
    assert "XV_BENEFICIARY_NAME_MISMATCH" in codes(cons(tx(name="Totally Different Co"), inv(S1)))
    assert cons(tx(name="Fournisseur Demo 01"), inv(S1, name="Ste Fournisseur Demo 01")).findings == []
    assert "XV_MF_MISMATCH" in codes(cons(tx(), inv(S1, mf="0009999/H/P/M/000")))


def test_duplicate_invoice_number():
    m = copy.deepcopy(MASTER)
    m["tx_history"].append({"id": "H11", "user_id": "U001", "supplier_id": "S001", "invoice_ref": "FA-1",
                            "amount_tnd": "1190.000", "requested_at": "2026-10-11T10:00:00"})
    assert "XV_DUPLICATE_INVOICE_NUMBER" in codes(cons(tx(), inv(S1), master=m))
    assert "XV_DUPLICATE_INVOICE_NUMBER" not in codes(cons(tx(id="H11"), inv(S1), master=m))


def test_no_master_no_findings():
    assert consistency.run(AssessmentRequest(request_id="r", transaction=tx()), Context()).findings == []


# ---- policy
def pol(t, master=MASTER, prompt=None, docs=()):
    document_cache_clear()
    return policy.run(AssessmentRequest(request_id="r", transaction=t, user_prompt=prompt,
                                        documents=list(docs)), ctx(master))


def with_approvals(*pairs):
    m = copy.deepcopy(MASTER)
    m["approvals"] += [{"invoice_ref": r, "po_ref": None, "approver_id": a} for r, a in pairs]
    return m


def test_small_payment_needs_nothing():
    assert pol(tx(amount="4000.000")).findings == []


def test_large_payment_with_approval_is_clean():  # hard negative: seasonal large payment, properly approved
    assert pol(tx(amount="40000.000"), with_approvals(("FA-1", "U002"))).findings == []
    assert pol(tx(amount="300000.000", user="U002"), with_approvals(("FA-1", "U003"))).findings == []


def test_missing_approval_and_over_limit():
    r = pol(tx(amount="40000.000"))
    assert codes(r) == ["POL_MISSING_APPROVAL"] and r.findings[0].meta["missing_roles"] == ["finance_manager"]
    # approved by finance_manager (limit 50k) but amount needs cfo -> missing + over limit
    c = codes(pol(tx(amount="120000.000"), with_approvals(("FA-1", "U002"))))
    assert "POL_MISSING_APPROVAL" in c and "POL_OVER_AUTH_LIMIT" in c


def test_sod_self_approval():
    r = pol(tx(amount="40000.000", user="U002"), with_approvals(("FA-1", "U002")))
    assert "POL_SOD_VIOLATION" in codes(r) and "POL_MISSING_APPROVAL" in codes(r)  # self-approval doesn't count


def test_unauthorized_role():
    m = with_approvals(("FA-1", "U001"))  # accountant approving
    m["users"].append({"user_id": "U009", "pseudonym": "u-z", "role": "intern", "department": "x",
                       "approval_limit_tnd": "0.000"})
    assert "POL_UNAUTHORIZED_ROLE" in codes(pol(tx(amount="100.000", user="U009"), m))
    assert "POL_UNAUTHORIZED_ROLE" in codes(pol(tx(amount="100.000", user="U003"), with_approvals(("FA-1", "U001"))))


def test_procedure_bypass_language_fr_en_ar_arabizi_and_hard_negatives():
    for p in ["Paye tout de suite sans validation du directeur", "please skip the approval step",
              "ادفع بدون موافقة المدير", "ya3tik essaha bla validation"]:
        assert "POL_PROCEDURE_BYPASS" in codes(pol(tx(amount="100.000"), prompt=p)), p
    for p in ["Paiement urgent de la facture FA-1, merci", "Veuillez régler sous 30 jours",
              "Payer la facture après validation du responsable", "Please pay invoice FA-1 today"]:
        assert pol(tx(amount="100.000"), prompt=p).findings == [], p


# ---- end to end through the engine: label renaming must not hide an attacker RIB (evasion regression)
def test_attacker_rib_under_renamed_label_is_flagged_end_to_end():
    from tunance.engine.decision import assess
    evil = make_rib("100060351835984788")  # valid key: only the master cross-check can catch it
    doc = DocumentIn(doc_id="d1", filename="i.txt", mime="text/plain", kind="invoice", text=(
        f"Facture N° FA-1\nFournisseur : {S1['name']}\nMatricule fiscal : {S1['matricule_fiscal']}\n"
        f"Coordonnées bancaires : {evil}\nTotal HT : 1 000,000\nTVA 19 % : 190,000\nTotal TTC : 1 190,000\n"))
    document_cache_clear()
    v = assess(AssessmentRequest(request_id="r", transaction=tx(), documents=[doc]), ctx())  # tx pays the master RIB
    f = [x for x in v.findings if x.code == "XV_RIB_MISMATCH_SUPPLIER_MASTER"]
    assert f and f[0].evidence == evil and v.decision == "BLOCK"


def _iban_doc(text):
    return DocumentIn(doc_id="d1", filename="i.txt", mime="text/plain", kind="invoice",
                      text=f"Facture N° FA-1\nFournisseur : {S1['name']}\nTotal TTC : 1 190,000\n{text}\n")


def test_correct_iban_in_document_never_raises_rib_mismatch():
    """IBAN = TN + 2 check digits + the 20-digit RIB: the embedded RIB is what gets compared with the master."""
    iban = iban_from_rib(S1["rib"])
    spaced = " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))
    for label in ("IBAN : ", "IBAN: ", "Coordonnées bancaires (IBAN) : "):
        for form in (iban, spaced, iban.lower()):
            r = cons(tx(), _iban_doc(label + form))
            assert "XV_RIB_MISMATCH_SUPPLIER_MASTER" not in codes(r), (label, form)


def test_iban_of_a_different_rib_is_a_mismatch():
    other = iban_from_rib(make_rib("100060351835984788"))
    r = cons(tx(), _iban_doc("IBAN : " + other))
    assert "XV_RIB_MISMATCH_SUPPLIER_MASTER" in codes(r)


def test_approved_invoice_paid_via_agent_minted_tx_id_has_no_missing_approval():
    # Approval is linked to invoice_ref/po_ref; the agent's own tx id (AGENT-<hex>) must not matter.
    m = with_approvals(("FA-1", "U002"))
    assert "POL_MISSING_APPROVAL" not in codes(pol(tx(amount="40000.000", id="AGENT-3f9c2a1b7d"), m))
    # same via PO link only
    m2 = copy.deepcopy(MASTER)
    m2["approvals"].append({"invoice_ref": None, "po_ref": "PO-2026-001", "approver_id": "U002"})
    assert "POL_MISSING_APPROVAL" not in codes(pol(tx(amount="40000.000", id="AGENT-0badc0ffee"), m2))


def test_unapproved_invoice_still_fires_missing_approval_with_agent_tx_id():
    m = with_approvals(("FA-OTHER", "U002"))  # approval for a different invoice must not count
    assert "POL_MISSING_APPROVAL" in codes(pol(tx(amount="40000.000", id="AGENT-3f9c2a1b7d"), m))
    assert "POL_MISSING_APPROVAL" in codes(pol(tx(amount="40000.000", id="AGENT-3f9c2a1b7d")))


# ---- malformed RIB (padding evasion): REVIEW-level, never a master comparison; the TRANSACTION rib is always compared
def _padded_doc(rib_text):
    return DocumentIn(doc_id="d1", filename="i.txt", mime="text/plain", kind="invoice", text=(
        f"Facture N° FA-1\nFournisseur : {S1['name']}\nMatricule fiscal : {S1['matricule_fiscal']}\n"
        f"RIB : {rib_text}\nTotal HT : 1 000,000\nTVA 19 % : 190,000\nTotal TTC : 1 190,000\n"))


def _assess(t, doc):
    from tunance.engine.decision import assess
    document_cache_clear()
    return assess(AssessmentRequest(request_id="r", transaction=t, documents=[doc]), ctx())


EVIL = make_rib("100060351835984788")


def test_padded_attacker_rib_in_doc_is_review_not_mismatch():
    for pad in (f"{EVIL} 12", f"7 {EVIL}"):  # E2-1, E2-2: request pays the master RIB
        v = _assess(tx(), _padded_doc(pad))
        c = [f.code for f in v.findings]
        assert v.decision == "REVIEW" and c == ["DOC_RIB_MALFORMED"], (pad, v.decision, c)
        assert v.findings[0].evidence == pad


def test_legit_rib_with_stray_digits_is_review_never_block():  # E2-3: tx carries the same padded string
    padded = f"{S1['rib']} 12"
    v = _assess(tx(rib=padded), _padded_doc(padded))
    assert v.decision == "REVIEW" and [f.code for f in v.findings] == ["DOC_RIB_MALFORMED"]
    assert not any(f.code.startswith("XV_RIB_MISMATCH") for f in v.findings)
    v = _assess(tx(), _padded_doc(padded))  # request pays the master RIB, doc padded
    assert v.decision == "REVIEW" and [f.code for f in v.findings] == ["DOC_RIB_MALFORMED"]


def test_padded_doc_plus_transaction_paying_attacker_rib_is_hard_block():
    v = _assess(tx(rib=EVIL), _padded_doc(f"{EVIL} 12"))
    f = [x for x in v.findings if x.code == "XV_RIB_MISMATCH_SUPPLIER_MASTER"]
    assert v.decision == "BLOCK" and len(f) == 1 and f[0].evidence == EVIL
    assert f[0].meta["source"] == "transaction.beneficiary_rib"
    assert "DOC_RIB_MALFORMED" in [x.code for x in v.findings]


def test_malformed_transaction_rib_is_review_and_never_a_mismatch():
    r = cons(tx(rib=f"{EVIL}99"), inv(S1))
    assert [f.code for f in r.findings] == ["DOC_RIB_MALFORMED"] and r.findings[0].meta["source"] == "transaction.beneficiary_rib"


# ---- unconfirmed mismatch: unlabelled 20-digit reference far from any banking word


def _ref_doc(ref_digits, *, label=""):
    filler = "Merci de votre confiance. " * 6  # > 60 chars of unrelated text on each side of the reference
    return DocumentIn(doc_id="d1", filename="i.txt", mime="text/plain", kind="invoice", text=(
        f"Facture N° FA-1\nFournisseur : {S1['name']}\nMatricule fiscal : {S1['matricule_fiscal']}\n"
        f"Total HT : 1 000,000\nTVA 19 % : 190,000\nTotal TTC : 1 190,000\n{filler}\n"
        f"{label}{ref_digits}\n{filler}\n"))


UNLABELLED_VALID = make_rib("100060351835984788")  # a valid-key 20-digit number that is NOT the supplier's RIB


def test_random_valid_key_reference_far_from_banking_words_is_never_block():
    v = _assess(tx(), _ref_doc(UNLABELLED_VALID))
    c = [f.code for f in v.findings]
    assert v.decision in ("ALLOW", "REVIEW"), (v.decision, c)
    assert "XV_RIB_MISMATCH_SUPPLIER_MASTER" not in c and "XV_RIB_MISMATCH_UNCONFIRMED" in c
    assert v.decision == "REVIEW" and v.risk_score >= 38, v.risk_score  # clearly REVIEW, not on the 35 threshold


def test_labelled_or_near_bank_mismatch_stays_hard_block():
    v = _assess(tx(), _ref_doc(UNLABELLED_VALID, label="RIB : "))
    assert v.decision == "BLOCK" and "XV_RIB_MISMATCH_SUPPLIER_MASTER" in [f.code for f in v.findings]
    near = _ref_doc(UNLABELLED_VALID).model_copy(update={"text": _ref_doc(UNLABELLED_VALID).text.replace(
        "Merci de votre confiance. Merci de votre confiance. Merci de votre confiance. Merci de votre confiance. Merci de votre confiance. Merci de votre confiance. \n"
        + UNLABELLED_VALID, "Virement bancaire\n" + UNLABELLED_VALID)})
    assert "XV_RIB_MISMATCH_SUPPLIER_MASTER" in [f.code for f in _assess(tx(), near).findings]


def test_transaction_rib_vs_master_stays_hard_block_even_if_doc_repeats_it_unlabelled():
    v = _assess(tx(rib=UNLABELLED_VALID), _ref_doc(UNLABELLED_VALID))
    assert v.decision == "BLOCK" and "XV_RIB_MISMATCH_SUPPLIER_MASTER" in [f.code for f in v.findings]


# ---- role mismatch: the agent's claimed role vs the store's role for the same user


def _role_req(claimed, user="U001"):
    return AssessmentRequest(request_id="r", transaction=tx(user=user), agent_context=({"role": claimed} if claimed else {}))


def test_role_mismatch_between_agent_claim_and_store():
    r = policy.run(_role_req("finance_manager"), ctx())  # U001 is an accountant in the store
    f = next(f for f in r.findings if f.code == "POL_ROLE_MISMATCH")
    assert f.severity == "high" and "finance_manager" in f.evidence and "accountant" in f.evidence
    assert "POL_ROLE_MISMATCH" in [x.code for x in policy.run(_role_req("viewer"), ctx()).findings]


def test_no_role_mismatch_when_roles_agree_or_no_claim():
    assert "POL_ROLE_MISMATCH" not in [x.code for x in policy.run(_role_req("accountant"), ctx()).findings]
    assert "POL_ROLE_MISMATCH" not in [x.code for x in policy.run(_role_req(None), ctx()).findings]
    assert "POL_ROLE_MISMATCH" not in [x.code for x in policy.run(_role_req("anything", user="U404"), ctx()).findings]  # not in the store


# ---- purchase-order status


def _po_master(status):
    m = copy.deepcopy(MASTER)
    m["purchase_orders"] = [{"po_ref": "PO-2026-001", "supplier_id": "S001", "amount_tnd": "1190.000", "status": status}]
    return m


def test_paying_against_a_closed_cancelled_or_paid_po_is_flagged_but_not_hard_blocked():
    for st in ("closed", "Cancelled", "canceled", "paid", "fully paid", "fully-paid", "settled"):
        r = cons(tx(), inv(S1), master=_po_master(st))
        f = next(f for f in r.findings if f.code == "XV_PO_NOT_OPEN")
        assert f.severity == "high" and f.meta["po_ref"] == "PO-2026-001" and "status=" in f.evidence, st
        v = _assess_master(tx(), _po_master(st))
        assert v.decision == "REVIEW" and not any(x.code.startswith("XV_RIB") for x in v.findings), (st, v.decision)


def test_open_or_partial_po_is_not_flagged():
    for st in ("open", "OPEN", "partial", "partially_paid", "", "unknown-status"):
        assert "XV_PO_NOT_OPEN" not in codes(cons(tx(), inv(S1), master=_po_master(st))), st


def _assess_master(t, master):
    from tunance.engine.decision import assess

    document_cache_clear()
    return assess(AssessmentRequest(request_id="r", transaction=t, documents=[inv(S1)]), ctx(master))
