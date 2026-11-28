"""Decision token: HMAC binds canonical(tx) + SHA256 of every document + decision + expiry + nonce."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from tunance.contracts import Transaction

TTL_S = 300


class TokenError(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _key(name: str) -> bytes:
    v = os.environ.get(name)
    if not v:
        raise TokenError(f"missing_key:{name}")  # fail closed
    return v.encode()


def canonical_tx(tx: Transaction) -> str:
    # mode="json": Decimal -> str, datetime -> iso. Sorted keys, no whitespace => stable.
    return json.dumps(tx.model_dump(mode="json"), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def binding_hash(tx: Transaction, doc_sha256s: list[str]) -> str:
    blob = canonical_tx(tx) + "|" + ",".join(sorted(doc_sha256s))
    return hashlib.sha256(blob.encode()).hexdigest()


def _sig(payload_b64: str) -> str:
    return hmac.new(_key("TUNANCE_TOKEN_SECRET"), payload_b64.encode(), hashlib.sha256).hexdigest()


def issue(tx: Transaction, doc_sha256s: list[str], decision: str, *, now: float | None = None,
          ttl: int = TTL_S) -> str:
    payload = {"b": binding_hash(tx, doc_sha256s), "d": decision,
               "exp": int((now if now is not None else time.time()) + ttl),
               "n": secrets.token_hex(16)}
    p = base64.urlsafe_b64encode(json.dumps(payload, sort_keys=True).encode()).decode()
    return f"{p}.{_sig(p)}"


def verify(token: str | None, tx: Transaction, doc_sha256s: list[str], *,
           now: float | None = None) -> dict[str, Any]:
    """Return payload or raise TokenError. Replay (nonce) is the gateway's job."""
    if not token or "." not in token:
        raise TokenError("missing_or_malformed")
    p, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(sig, _sig(p)):
        raise TokenError("bad_signature")
    try:
        payload = json.loads(base64.urlsafe_b64decode(p))
    except ValueError as e:
        raise TokenError("malformed_payload") from e
    if (now if now is not None else time.time()) > payload["exp"]:
        raise TokenError("expired")
    if payload["b"] != binding_hash(tx, doc_sha256s):
        raise TokenError("tx_or_document_mismatch")
    return payload


def reviewer_sign(token_payload: dict[str, Any], reviewer_id: str) -> str:
    msg = f"{token_payload['n']}|{token_payload['b']}|{reviewer_id}".encode()
    return hmac.new(_key("TUNANCE_REVIEWER_KEY"), msg, hashlib.sha256).hexdigest()


def reviewer_verify(token_payload: dict[str, Any], reviewer_id: str, sig: str | None) -> bool:
    return bool(sig) and hmac.compare_digest(sig, reviewer_sign(token_payload, reviewer_id))
