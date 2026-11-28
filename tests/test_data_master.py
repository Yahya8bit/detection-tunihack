import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from data.generator.master import build

from tunance.tn.matricule import is_valid_mf_format
from tunance.tn.rib import is_valid_rib

FIX = json.loads((Path(__file__).parent / "fixtures/master_small.json").read_text())


def test_schema_matches_fixture_and_valid():
    m, _ = build(12)
    assert set(m) == set(FIX)
    for k in FIX:
        if FIX[k] and isinstance(FIX[k], list) and m[k]:  # approvals: none stored for history payments (no invoice/PO ref)
            assert set(m[k][0]) == set(FIX[k][0]), k
    assert len(m["suppliers"]) == 40 and len(m["users"]) >= 25
    assert all(is_valid_rib(s["rib"]) and is_valid_mf_format(s["matricule_fiscal"]) for s in m["suppliers"])
    assert len({s["rib"] for s in m["suppliers"]}) == 40
    assert all(s["name"].startswith("SARL Fournisseur Demo") for s in m["suppliers"])


def test_deterministic():
    assert build(12)[0] == build(12)[0] and build(12)[0] != build(13)[0]
