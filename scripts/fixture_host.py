"""TEST ONLY: simulate an authenticated host. Never use payload-derived identity in production."""
from datetime import datetime
from tunance.trusted_context import TrustedContext,operation_digest
import json

def context_for(req,case=None):
    case=case or {}; idx={'USER-01':0,'USER-02':1,'USER-03':2}[req.user_id]; day=case.get('as_of','2026-11-28'); hour=case.get('hour',13)
    return TrustedContext(req.user_id,req.session_id,datetime.fromisoformat(f'{day}T{hour:02d}:00:00+01:00'),case.get('device_id',f'DEV-{idx}-0'),['Sfax','Sousse','Tunis'][idx],True,case.get('requests_last_10_min',1),operation_digest(req.requested_operation),tuple((d.reference,d.sha256,d.kind) for d in req.documents))

def env_for(ctx):
    return {'TUNANCE_HOST_USER':ctx.user_id,'TUNANCE_HOST_SESSION':ctx.session_id,'TUNANCE_HOST_TIME':ctx.as_of.isoformat(),'TUNANCE_HOST_DEVICE':ctx.device_id or '', 'TUNANCE_HOST_CITY':ctx.city or '', 'TUNANCE_HOST_MFA':str(ctx.mfa_verified).lower(),'TUNANCE_HOST_REQUEST_COUNT':str(ctx.requests_last_10_min),'TUNANCE_HOST_OPERATION_SHA256':ctx.operation_sha256 or '', 'TUNANCE_HOST_DOCUMENTS':json.dumps(ctx.allowed_documents)}
