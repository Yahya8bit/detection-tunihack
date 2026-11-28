from sqlalchemy import select

from tunance.store import models as m
from tunance.store.db import get_engine, get_session
from tunance.store.seed import add_document, load


def test_seed_and_document_hash(tmp_path):
    eng = get_engine(f"sqlite:///{tmp_path}/t.db")
    c = load(engine=eng)
    assert c["suppliers"] == 3 and c["users"] == 3
    s = get_session(eng)
    assert s.scalar(select(m.Supplier).where(m.Supplier.supplier_id == "S001")).rib
    f = tmp_path / "inv.pdf"
    f.write_bytes(b"x")
    d = add_document(s, "D1", f, invoice_ref="INV-1")
    assert len(d.sha256) == 64 and s.get(m.Document, "D1").invoice_ref == "INV-1"
    load(engine=eng)  # idempotent reseed
