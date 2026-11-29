# Unseen run #1: harness crash, no results

- Run 1 of 2 was registered (`unseen_runs.json`, 2026-11-28T22:29:25Z, git 1be0b97, lock sha256 6634ec2c...) and then aborted
  before any case was scored. No `test_predictions.json` or `test_metrics.json` exists. The run is counted as used (1 of 2).
- Error: `sqlalchemy.exc.IntegrityError: UNIQUE constraint failed: purchase_orders.po_ref` while the eval harness seeded the
  per-case store (master + case overlay), first row `PO-U-001`.
- Cause (data/harness, not a detector): `data/splits/test_master.json` contains the purchase orders, and every case's own
  overlay repeats them: 65 of 65 overlay purchase orders have the same `po_ref` as a test-master row (also 40 of 40 overlay
  `tx_history` ids and 64 of 64 overlay approvals are identical to test-master rows). The harness appends overlay rows to the
  master rows, which collides on the primary key. The dev split never has this overlap.
- Nothing was changed in code, config, models or data during or after the run. The detector never ran on a test case.
