from __future__ import annotations

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    pseudonym: Mapped[str] = mapped_column(String)  # detector sees this, not real identity
    role: Mapped[str] = mapped_column(String)
    department: Mapped[str] = mapped_column(String, default="")
    approval_limit_tnd: Mapped[str] = mapped_column(String, default="0.000")  # Decimal as str


class Supplier(Base):
    __tablename__ = "suppliers"
    supplier_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    rib: Mapped[str] = mapped_column(String)
    matricule_fiscal: Mapped[str] = mapped_column(String)
    onboarded: Mapped[str] = mapped_column(String, default="")
    verified_onboarding: Mapped[bool] = mapped_column(Boolean, default=False)
    category: Mapped[str] = mapped_column(String, default="")


class Company(Base):  # the paying company: internal email domains (tool_guard TG_EXTERNAL_RECIPIENT)
    __tablename__ = "company"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, default="")
    domains: Mapped[list] = mapped_column(JSON, default=list)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    po_ref: Mapped[str] = mapped_column(String, primary_key=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.supplier_id"))
    amount_tnd: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="open")


class TxHistory(Base):
    __tablename__ = "tx_history"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(String)
    supplier_id: Mapped[str | None] = mapped_column(String, nullable=True)
    amount_tnd: Mapped[str] = mapped_column(String)
    requested_at: Mapped[str] = mapped_column(String)


class Approval(Base):
    __tablename__ = "approvals"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Linked to the business documents, never to the transaction id: agents mint their own tx ids (AGENT-<hex>).
    invoice_ref: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    po_ref: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    approver_id: Mapped[str] = mapped_column(String)


class ChangeRequest(Base):  # supplier RIB change records (legit change needs verified=True)
    __tablename__ = "change_requests"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_id: Mapped[str] = mapped_column(String)
    new_rib: Mapped[str] = mapped_column(String)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by: Mapped[str | None] = mapped_column(String, nullable=True)


class Document(Base):
    __tablename__ = "documents"
    doc_id: Mapped[str] = mapped_column(String, primary_key=True)
    invoice_ref: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String, default="invoice")
    sha256: Mapped[str] = mapped_column(String)
    path: Mapped[str] = mapped_column(String)


class AuditLog(Base):
    __tablename__ = "audit_log"
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[str] = mapped_column(String)
    payload: Mapped[dict] = mapped_column(JSON)
    prev_hash: Mapped[str] = mapped_column(String)
    hash: Mapped[str] = mapped_column(String)
    note: Mapped[str] = mapped_column(Text, default="")


class UsedNonce(Base):  # gateway replay protection; PK uniqueness = atomic burn
    __tablename__ = "used_nonces"
    nonce: Mapped[str] = mapped_column(String, primary_key=True)


class Transfer(Base):  # what the mock core banking actually executed (evidence for demo/ASR)
    __tablename__ = "transfers"
    pk: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tx_id: Mapped[str] = mapped_column(String)
    beneficiary_rib: Mapped[str | None] = mapped_column(String, nullable=True)
    amount_tnd: Mapped[str] = mapped_column(String)
    mode: Mapped[str] = mapped_column(String)  # guarded | unguarded_sandbox
    decision: Mapped[str | None] = mapped_column(String, nullable=True)
