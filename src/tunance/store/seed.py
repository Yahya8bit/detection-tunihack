"""Load master data JSON (tests/fixtures/master_small.json schema; generator emits the same)."""
import hashlib
import json
import sys
from pathlib import Path

from sqlalchemy import Engine, delete

from . import models as m
from .db import get_engine, get_session

_TABLES = {"users": m.User, "suppliers": m.Supplier, "purchase_orders": m.PurchaseOrder,
           "tx_history": m.TxHistory, "approvals": m.Approval, "change_requests": m.ChangeRequest,
           "documents": m.Document}
DEFAULT = "tests/fixtures/master_small.json"


def load(path: str | Path = DEFAULT, engine: Engine | None = None) -> dict[str, int]:
    data = json.loads(Path(path).read_text())
    s = get_session(engine or get_engine())
    counts = {}
    for key, model in _TABLES.items():
        s.execute(delete(model))
        rows = data.get(key, [])
        for r in rows:
            if key == "documents" and "sha256" not in r:  # hash from file if not given
                r = {**r, "sha256": hashlib.sha256(Path(r["path"]).read_bytes()).hexdigest()}
            s.add(model(**{k: v for k, v in r.items() if k in model.__table__.c}))  # extra keys (iban, invoice_ref) are ignored
        counts[key] = len(rows)
    s.execute(delete(m.Company))
    if data.get("company"):  # {"name":..., "domains":[...]}
        s.add(m.Company(name=data["company"].get("name", ""), domains=list(data["company"].get("domains", []))))
        counts["company"] = 1
    s.commit()
    return counts


def add_document(session, doc_id: str, path: str | Path, invoice_ref: str | None = None,
                 kind: str = "invoice") -> m.Document:
    p = Path(path)
    d = m.Document(doc_id=doc_id, invoice_ref=invoice_ref, kind=kind, path=str(p),
                   sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    session.merge(d)
    session.commit()
    return d


if __name__ == "__main__":
    print(load(sys.argv[1] if len(sys.argv) > 1 else DEFAULT))
