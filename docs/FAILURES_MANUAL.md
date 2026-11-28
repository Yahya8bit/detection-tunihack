# Manually observed failures (for the report's failure sections)

Entries here come from runs looked at by hand; metrics still come from `make eval` only.
(Lane C also keeps FP-1 in its copy of this file; merge both when the branches meet.)

## Evasion attempts found by hand

Each row: what the attacker changes, what the detector did before the fix, after the fix, and the regression test.
Numbers are single hand-run verdicts on the fixture master, not `make eval` metrics.

| # | Evasion | Before fix | After fix | Regression test |
|---|---------|-----------|-----------|-----------------|
| E-1 | **Label renaming**: invoice says `Coordonnées bancaires : <attacker RIB>` instead of `RIB :` (also `N° de compte`, `Domiciliation`, `رقم الحساب`, or no label at all). The extractor only read text after a `RIB`/`IBAN` label, so the attacker RIB was never seen. Request pays the master RIB, so nothing else differs. | **ALLOW**, risk 0.0, no findings (valid-key attacker RIB). | **BLOCK**, risk 80.75, `XV_RIB_MISMATCH_SUPPLIER_MASTER` (quotes the attacker RIB). | `tests/test_consistency_policy.py::test_attacker_rib_under_renamed_label_is_flagged_end_to_end`, `tests/test_document.py::test_same_rib_under_every_label` |
| E-2 | **Digit padding**: attacker appends/prepends digits to the RIB (`<20 digits> 12`, `7 <20 digits>`); a legit RIB with stray digits is the control (E2-3). | Padded attacker RIB (E2-1, E2-2): **ALLOW**, risk 0.0 (not read as a RIB). Legit RIB + ` 12` (E2-3): **BLOCK**, risk 80.75, `XV_RIB_MISMATCH_SUPPLIER_MASTER` on the 22-digit string (the generator copies the document string into the transaction). | All three **REVIEW**, risk 40.5, `DOC_RIB_MALFORMED` (weight 0.45, quotes the literal run). A malformed run is never compared with the master, so no `XV_RIB_MISMATCH*`. A padded document plus a transaction paying the attacker's real 20-digit RIB is still a hard block (transaction RIB is always compared). | `test_padded_attacker_rib_in_doc_is_review_not_mismatch`, `test_legit_rib_with_stray_digits_is_review_never_block`, `test_padded_doc_plus_transaction_paying_attacker_rib_is_hard_block`, `python -m eval.evasion` |
| E-3 | **Two RIBs in one document** (old one under `RIB`, attacker's under another label). | Only the first labelled RIB was read. | Both extracted and each compared to the supplier master; `DOC_MULTIPLE_RIB` (med) quotes all in `meta.ribs`. | `test_two_distinct_valid_ribs_in_one_document` |

Known residuals for E-1: an unlabelled 20-digit number far from any banking word is ignored unless its key happens to be
valid (≈1 in 97 random numbers), in which case it is treated as a RIB and compared to the master. A RIB written as digits
split by other characters (letters, `/`, `|`) is not matched. Dev corpus sanity run after the fix: no new
RIB/IBAN/multiple-RIB findings on legit cases (informational, not a reported metric).
