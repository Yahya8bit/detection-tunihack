"""SQLite storage for dashboard inspections.

One row per inspection. The engine's Request/Diagnostic are stored as JSON so the
dashboard never has to change when the engine's detection internals change.
"""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

SOURCES = ("agent", "manual")  # the channel an operation came through
DECISIONS = ("ACCEPT", "REVIEW", "REJECT", "NO_VERDICT")
REVIEW_STATUSES = ("not_required", "pending", "approved", "rejected", "blocked")

SCHEMA = """
CREATE TABLE IF NOT EXISTS inspections (
    id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('agent','manual')),
    created_at TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('ACCEPT','REVIEW','REJECT','NO_VERDICT')),
    error TEXT,
    request_json TEXT NOT NULL,
    diagnostic_json TEXT,
    review_status TEXT NOT NULL CHECK (review_status IN ('not_required','pending','approved','rejected','blocked')),
    reviewer TEXT,
    review_note TEXT,
    reviewed_at TEXT,
    upload_name TEXT,
    token TEXT,
    tx_json TEXT,
    execution_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_inspections_created ON inspections (created_at DESC);
"""


def data_dir() -> Path:
    """Runtime data folder (database + uploads). Read at call time so tests can override it."""
    path = Path(os.environ.get("DASHBOARD_DATA_DIR") or Path(__file__).resolve().parent / "data")
    path.mkdir(parents=True, exist_ok=True)
    return path


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@contextmanager
def connect():
    conn = sqlite3.connect(data_dir() / "dashboard.db")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _view(row: sqlite3.Row, internal: bool = False) -> dict:
    """API view. The decision token and the transaction stay server-side (internal=True returns them)."""
    d = dict(row)
    d["request"] = json.loads(d.pop("request_json"))
    diag = d.pop("diagnostic_json")
    d["diagnostic"] = json.loads(diag) if diag else None
    tx, ex, token = d.pop("tx_json"), d.pop("execution_json"), d.pop("token")
    d["execution"] = json.loads(ex) if ex else None
    if internal:
        d["tx"], d["token"] = (json.loads(tx) if tx else None), token
    return d


def insert(*, request_id, source, decision, error, request, diagnostic, review_status,
           upload_name=None, created_at=None, token=None, tx=None) -> dict:
    """created_at is only for seeding demo data with spread-out dates; live inspections use 'now'."""
    record_id = "R-" + uuid.uuid4().hex[:12]
    with connect() as conn:
        conn.execute(
            "INSERT INTO inspections (id, request_id, source, created_at, decision, error, request_json,"
            " diagnostic_json, review_status, upload_name, token, tx_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                record_id, request_id, source, created_at or now_iso(), decision, error,
                json.dumps(request, ensure_ascii=False),
                json.dumps(diagnostic, ensure_ascii=False) if diagnostic is not None else None,
                review_status, upload_name, token, json.dumps(tx, ensure_ascii=False) if tx else None,
            ),
        )
    return get(record_id)


def get(record_id: str, internal: bool = False) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM inspections WHERE id = ?", (record_id,)).fetchone()
    return _view(row, internal) if row else None


def set_execution(record_id: str, execution: dict) -> None:
    """What the payment gateway answered (PAID or REJECTED, with the reason)."""
    with connect() as conn:
        conn.execute("UPDATE inspections SET execution_json = ? WHERE id = ?", (json.dumps(execution), record_id))


def list_records(*, source=None, decision=None, review_status=None, pending_only=False,
                 reviewed_only=False, limit=100) -> list[dict]:
    where, args = [], []
    if source:
        where.append("source = ?"); args.append(source)
    if decision:
        where.append("decision = ?"); args.append(decision)
    if review_status:
        where.append("review_status = ?"); args.append(review_status)
    if pending_only:
        where.append("review_status = 'pending'")
    if reviewed_only:
        where.append("review_status != 'pending'")
    sql = "SELECT * FROM inspections"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
    args.append(limit)
    with connect() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [_view(r) for r in rows]


def set_review(record_id: str, status: str, reviewer: str, note: str | None) -> bool:
    """Record a human decision. Only a pending item can be decided, exactly once."""
    with connect() as conn:
        cur = conn.execute(
            "UPDATE inspections SET review_status = ?, reviewer = ?, review_note = ?, reviewed_at = ?"
            " WHERE id = ? AND review_status = 'pending'",
            (status, reviewer, note, now_iso(), record_id),
        )
        return cur.rowcount == 1


def exists(request_id: str, source: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM inspections WHERE request_id = ? AND source = ? LIMIT 1", (request_id, source)
        ).fetchone()
    return row is not None


def clear() -> None:
    """Delete every record (demo reset only)."""
    with connect() as conn:
        conn.execute("DELETE FROM inspections")


def count() -> int:
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM inspections").fetchone()[0]


def stats() -> dict:
    with connect() as conn:
        by_decision = {d: 0 for d in DECISIONS}
        for r in conn.execute("SELECT decision, COUNT(*) c FROM inspections GROUP BY decision"):
            by_decision[r["decision"]] = r["c"]
        by_source = {s: 0 for s in SOURCES}
        for r in conn.execute("SELECT source, COUNT(*) c FROM inspections GROUP BY source"):
            by_source[r["source"]] = r["c"]
        by_review = {s: 0 for s in REVIEW_STATUSES}
        for r in conn.execute("SELECT review_status, COUNT(*) c FROM inspections GROUP BY review_status"):
            by_review[r["review_status"]] = r["c"]
        # Money view (millimes). Items with no amount count as 0 here but still count as items.
        amount_by_decision = {d: 0 for d in DECISIONS}
        amount_by_review = {s: 0 for s in REVIEW_STATUSES}
        for r in conn.execute("SELECT decision, review_status, request_json FROM inspections"):
            op = json.loads(r["request_json"]).get("requested_operation") or {}
            amount = op.get("amount_millimes") or 0
            amount_by_decision[r["decision"]] += amount
            amount_by_review[r["review_status"]] += amount
    return {"total": sum(by_decision.values()), "by_decision": by_decision,
            "by_source": by_source, "by_review_status": by_review,
            "amount_millimes_by_decision": amount_by_decision,
            "amount_millimes_by_review_status": amount_by_review}


def trends(days: int = 14) -> list[dict]:
    """Value (millimes) and count per UTC day for the last `days` days, oldest first, zero-filled."""
    today = datetime.now(UTC).date()
    first = today - timedelta(days=days - 1)
    buckets = {(first + timedelta(days=i)).isoformat():
               {**{d: 0 for d in DECISIONS}, "count": 0} for i in range(days)}
    with connect() as conn:
        rows = conn.execute("SELECT created_at, decision, request_json FROM inspections WHERE created_at >= ?",
                            (first.isoformat(),)).fetchall()
    for r in rows:
        day = r["created_at"][:10]
        if day not in buckets:
            continue
        op = json.loads(r["request_json"]).get("requested_operation") or {}
        buckets[day][r["decision"]] += op.get("amount_millimes") or 0
        buckets[day]["count"] += 1
    return [{"date": day, **vals} for day, vals in buckets.items()]
