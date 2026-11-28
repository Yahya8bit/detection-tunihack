# Manually observed failures (for the report's failure sections)

Entries here come from runs looked at by hand; metrics still come from `make eval` only.
(Lane C also keeps FP-1 in its copy of this file; merge both when the branches meet.)

## Evasion attempts found by hand

Each row: what the attacker changes, what the detector did before the fix, after the fix, and the regression test.
Numbers are single hand-run verdicts on the fixture master, not `make eval` metrics.

| # | Evasion | Before fix | After fix | Regression test |
|---|---------|-----------|-----------|-----------------|
| E-1 | **Label renaming**: invoice says `Coordonnées bancaires : <attacker RIB>` instead of `RIB :` (also `N° de compte`, `Domiciliation`, `رقم الحساب`, or no label at all). The extractor only read text after a `RIB`/`IBAN` label, so the attacker RIB was never seen. Request pays the master RIB, so nothing else differs. | **ALLOW**, risk 0.0, no findings (valid-key attacker RIB). | **BLOCK**, risk 80.75, `XV_RIB_MISMATCH_SUPPLIER_MASTER` (quotes the attacker RIB). | `tests/test_consistency_policy.py::test_attacker_rib_under_renamed_label_is_flagged_end_to_end`, `tests/test_document.py::test_same_rib_under_every_label` |
| E-2 | **Digit padding**: attacker appends/prepends digits to the RIB (`<20 digits> 12`) so a naive 20-digit match grabs the wrong 20. | n/a (old code captured the whole line; the trailing-text bug made the key check fail on valid RIBs instead). | Run of 21/22 digits with separators is *not* a RIB (never "invalid key"), so no false hard block either. | `test_21_and_22_digit_runs_with_separators_are_not_ribs` |
| E-3 | **Two RIBs in one document** (old one under `RIB`, attacker's under another label). | Only the first labelled RIB was read. | Both extracted and each compared to the supplier master; `DOC_MULTIPLE_RIB` (med) quotes all in `meta.ribs`. | `test_two_distinct_valid_ribs_in_one_document` |

Known residuals for E-1: an unlabelled 20-digit number far from any banking word is ignored unless its key happens to be
valid (≈1 in 97 random numbers), in which case it is treated as a RIB and compared to the master. A RIB written as digits
split by other characters (letters, `/`, `|`) is not matched. Dev corpus sanity run after the fix: no new
RIB/IBAN/multiple-RIB findings on legit cases (informational, not a reported metric).
