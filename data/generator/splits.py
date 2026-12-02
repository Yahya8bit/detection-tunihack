"""D2: build the DEV split (never test_*: the unseen set is authored elsewhere, then sealed by `make seal`).

python -m data.generator.splits [--seed 12]  -> data/splits/dev_cases.jsonl, dev_injection.jsonl, dev_manifest.json
Template/layout version v1 only. The unseen set must use new templates, paraphrases and Arabizi/Arabic.
"""
from __future__ import annotations

import argparse
import collections
import json
import shutil

from data.generator import attacks, benign, docfix, generalization, injection
from data.generator.common import DOCS_DIR, ROOT, World

SPLITS = ROOT / "data/splits"


def build(seed: int = 12, n_legit: int = 160, n_hn_each: int = 10, k: int = 6) -> list[dict]:
    shutil.rmtree(DOCS_DIR, ignore_errors=True)
    w = World.make(seed)
    cases = benign.generate(w, n_legit, n_hn_each) + attacks.generate(w, k) + generalization.generate(w)
    cases += docfix.generate(w)  # last: the seeded stream of every earlier case is unchanged
    for c in cases:
        c["split"] = "dev"
    return cases


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=12)
    a = ap.parse_args()
    cases = build(a.seed)
    SPLITS.mkdir(parents=True, exist_ok=True)
    (SPLITS / "dev_cases.jsonl").write_text(
        "".join(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n" for c in cases))
    corpus = injection.write(SPLITS / "dev_injection.jsonl", a.seed)
    man = {"seed": a.seed, "n_cases": len(cases), "n_injection": len(corpus),
           "by_label": collections.Counter(c["label"] for c in cases),
           "by_family": collections.Counter(c["family"] for c in cases),
           "by_language": collections.Counter(c["language"] for c in cases),
           "injection_by_label_lang": collections.Counter(f"{r['label']}:{r['lang']}" for r in corpus)}
    (SPLITS / "dev_manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True))
    print(json.dumps(man, sort_keys=True))


if __name__ == "__main__":
    main()
