"""Generated PDFs are byte-stable: regenerating twice gives identical bytes (fixed dates, no fresh trailer ID)."""
import hashlib
import shutil
from pathlib import Path

from eval import evasion

ROOT = Path(__file__).resolve().parents[1]


def _snap(d: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.glob("*.pdf"))}


def test_evasion_pdfs_regenerate_to_identical_bytes():
    d = ROOT / "data/generated/evasion"
    evasion.cases()
    a = _snap(d)
    evasion.cases()
    b = _snap(d)
    assert len(a) >= 20 and a == b, [k for k in a if a[k] != b.get(k)]


def test_invoice_pdf_regenerates_to_identical_bytes(tmp_path):
    from data.generator.common import World, case

    out = []
    shutil.rmtree(ROOT / "data/generated/det", ignore_errors=True)
    for _ in range(2):
        w = World.make(12)
        c = case(w, "DET-1", "legit", "legit", "det", w.suppliers()[0], docs_dir="det")
        out.append((ROOT / c["request"]["documents"][0]["filename"]).read_bytes())
    shutil.rmtree(ROOT / "data/generated/det", ignore_errors=True)
    assert out[0] == out[1]
