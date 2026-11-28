"""Append-only hash-chained audit log."""
import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tunance.store.models import AuditLog

GENESIS = "0" * 64


def _h(prev: str, ts: str, payload: dict[str, Any]) -> str:
    blob = prev + ts + json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def append(s: Session, payload: dict[str, Any]) -> str:
    payload = json.loads(json.dumps(payload))  # force JSON-roundtrippable form before hashing
    last = s.scalars(select(AuditLog).order_by(AuditLog.seq.desc()).limit(1)).first()
    prev = last.hash if last else GENESIS
    ts = datetime.now(UTC).isoformat()
    row = AuditLog(ts=ts, payload=payload, prev_hash=prev, hash=_h(prev, ts, payload))
    s.add(row)
    s.commit()
    return row.hash


def verify(s: Session) -> tuple[bool, int | None]:
    """(ok, first_bad_seq)."""
    prev = GENESIS
    for r in s.scalars(select(AuditLog).order_by(AuditLog.seq)):
        if r.prev_hash != prev or r.hash != _h(prev, r.ts, r.payload):
            return False, r.seq
        prev = r.hash
    return True, None
