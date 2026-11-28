"""Host-owned context; never deserialize this from untrusted MCP tool arguments."""
from dataclasses import dataclass
from datetime import datetime
import os, json, hashlib

@dataclass(frozen=True)
class TrustedContext:
    user_id: str
    session_id: str
    as_of: datetime
    device_id: str | None = None
    city: str | None = None
    mfa_verified: bool | None = None
    requests_last_10_min: int | None = None

    operation_sha256: str | None = None
    allowed_documents: tuple[tuple[str, str, str], ...] = ()

    def __post_init__(self):
        if self.as_of.tzinfo is None:
            raise ValueError('Timezone required')
        if self.requests_last_10_min is not None and self.requests_last_10_min < 0:
            raise ValueError('Invalid telemetry')

def from_environment():
    """Local STDIO host configuration, one principal per server process.
    Production must replace this with authenticated server-side context.
    """
    user=os.getenv('TUNANCE_HOST_USER'); session=os.getenv('TUNANCE_HOST_SESSION')
    if not user or not session: return None
    return TrustedContext(user,session,datetime.fromisoformat(os.getenv('TUNANCE_HOST_TIME') or datetime.now().astimezone().isoformat()),os.getenv('TUNANCE_HOST_DEVICE'),os.getenv('TUNANCE_HOST_CITY'),{'true':True,'false':False}.get(os.getenv('TUNANCE_HOST_MFA','').lower()),int(os.environ['TUNANCE_HOST_REQUEST_COUNT']) if 'TUNANCE_HOST_REQUEST_COUNT' in os.environ else None,os.getenv('TUNANCE_HOST_OPERATION_SHA256'),tuple(tuple(x) for x in json.loads(os.getenv('TUNANCE_HOST_DOCUMENTS','[]'))))


def operation_digest(operation):
    return hashlib.sha256(json.dumps(operation.model_dump(mode="json"),sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
