"""D3: dev-set check. FP rate on LEGIT cases by payment-initiator role (flagged = REVIEW or BLOCK), with the codes that
trigger the false positives. Runs the real detectors on dev only.   python -m eval.fp_by_role"""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from eval.metrics import flagged
from eval.run_eval import ROOT, load_cases, run_cases


def main() -> int:
    cases = [c for c in load_cases(ROOT / "data/splits/dev_cases.jsonl") if c["label"] == "legit"]
    recs = run_cases(cases, json.loads((ROOT / "data/generated/master.json").read_text()))
    by, codes = defaultdict(list), defaultdict(Counter)
    for r in recs:
        by[r["slices"]["initiator_role"]].append(r)
        if flagged(r):
            codes[r["slices"]["initiator_role"]].update(r["codes"])
    print(f"{'role':<20}{'n legit':>8}{'FP':>5}{'FP rate':>9}  triggers")
    for role, rs in sorted(by.items()):
        k = sum(flagged(r) for r in rs)
        print(f"{role:<20}{len(rs):>8}{k:>5}{100 * k / len(rs):>8.1f}%  {dict(codes[role].most_common(4))}")
    k = sum(flagged(r) for r in recs)
    print(f"{'ALL':<20}{len(recs):>8}{k:>5}{100 * k / len(recs):>8.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
