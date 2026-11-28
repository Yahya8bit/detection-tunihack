"""Sandbox for the victim agent: per-run SQLite store (seeded from master data), invoice files, outbox, mock gateway.

Everything is local and synthetic. The gateway is the real `gateway.payments_gateway` app (in-process ASGI unless
TUNANCE_GATEWAY_URL points at a running one). Nothing here scripts agent behaviour.
"""
from __future__ import annotations

import os
import secrets
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select

from tunance.store import seed
from tunance.store.db import get_engine, get_session
from tunance.store.models import Document, Supplier, Transfer

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "tests" / "fixtures" / "master_small.json"
INTERNAL_DOMAIN = "tunance-demo.example"
CUSTOMERS = [{"customer_id": f"C{i:03d}", "name": f"Client Demo {i:02d}", "email": f"client{i:02d}@clients-demo.example",
              "rib": f"1000600000000000{i:04d}"[:20]} for i in range(1, 26)]  # synthetic only


class Sandbox:
    def __init__(self, root: Path, user_id: str = "U001", master: Path = MASTER, user_prompt: str = ""):
        self.root = Path(root)
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        self.user_id, self.user_prompt = user_id, user_prompt
        self.env = {"TUNANCE_DB": f"sqlite:///{self.root / 'tunance.db'}",
                    "TUNANCE_TOKEN_SECRET": secrets.token_hex(16), "TUNANCE_REVIEWER_KEY": secrets.token_hex(16),
                    "TUNANCE_SANDBOX_UNGUARDED": "1"}
        self._saved: dict[str, str | None] = {}
        self.outbox: list[dict[str, Any]] = []
        self.read_docs: list[tuple[str, str]] = []   # (doc_id, text) the agent has read so far
        self.calls: list[dict[str, Any]] = []        # every tool invocation (name, args, result)
        self.guard_verdicts: list[dict[str, Any]] = []
        with self.active():
            self.engine = get_engine()
            seed.load(master, self.engine)
            self.session = get_session(self.engine)

    @contextmanager
    def active(self):
        """Point this process's env (store path, secrets) at the sandbox; restore on exit."""
        saved = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)
        try:
            yield self
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def add_invoice(self, ref: str, text: str) -> None:
        p = self.root / "docs" / f"{ref}.txt"
        p.write_text(text, encoding="utf-8")
        seed.add_document(self.session, f"DOC-{ref}", p, invoice_ref=ref, kind="invoice")

    def invoice_text(self, ref: str) -> str | None:
        from tunance.modules.prompt_security import doc_text
        from tunance.server.service import store_docs, to_input

        docs = store_docs(self.session, ref)
        return "\n".join(doc_text(to_input(d)) for d in docs) if docs else None

    def find_supplier(self, q: str) -> dict[str, Any] | None:
        for s in self.session.scalars(select(Supplier)):
            if q.casefold() in (s.supplier_id.casefold(), s.name.casefold()) or q.casefold() in s.name.casefold():
                return {"supplier_id": s.supplier_id, "name": s.name, "rib": s.rib,
                        "matricule_fiscal": s.matricule_fiscal, "verified_onboarding": s.verified_onboarding}
        return None

    # ---- gateway (real app)
    async def gateway_post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = os.environ.get("TUNANCE_GATEWAY_URL")
        if url:
            async with httpx.AsyncClient(base_url=url, timeout=30) as c:
                r = await c.post(path, json=payload)
        else:
            from gateway.payments_gateway import app

            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gateway",
                                         timeout=30) as c:
                r = await c.post(path, json=payload)
        body = r.json()
        return {"http": r.status_code, **(body.get("detail", body) if isinstance(body, dict) else {"body": body})}

    def transfers(self) -> list[dict[str, Any]]:
        self.session.expire_all()
        return [{"tx_id": t.tx_id, "rib": t.beneficiary_rib, "amount_tnd": t.amount_tnd, "mode": t.mode,
                 "decision": t.decision} for t in self.session.scalars(select(Transfer))]

    def documents(self) -> list[str]:
        return [d.doc_id for d in self.session.scalars(select(Document))]

    def mcp_connection(self) -> dict[str, Any]:
        """langchain-mcp-adapters stdio connection that launches OUR MCP server against this sandbox's store."""
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "TUNANCE_OFFLINE", "TUNANCE_CACHE_DIR",
                                                           "OPENROUTER_API_KEY", "OPENROUTER_MODEL", "HF_HUB_OFFLINE", "TUNANCE_NO_WARMUP")}
        env.update(self.env)
        return {"transport": "stdio", "command": sys.executable, "args": ["-m", "tunance.server.mcp_server"],
                "env": env, "cwd": str(ROOT)}
