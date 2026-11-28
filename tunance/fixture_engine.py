import json, hashlib
from pathlib import Path
from tunance.schemas import Request, Diagnostic, WorkerResult
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
WORKERS = ['W01','W02','W03','W04','W05','W06']
def digest(req):
    return hashlib.sha256(json.dumps(req.model_dump(mode='json'),sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def inspect(req: Request) -> Diagnostic:
    # Replay only exact known fixtures. Never reuse a verdict for altered input.
    if not all(c.isalnum() or c in '-_' for c in req.request_id):
        raise ValueError('Invalid request ID')
    folder=DATA/'output'/req.request_id
    source=DATA/'input'/'requests'/f'{req.request_id}.json'
    if not source.is_file() or digest(Request.model_validate_json(source.read_text(encoding='utf8'))) != digest(req):
        raise ValueError('Unsupported or altered fixture; no security verdict available')
    for doc in req.documents:
        p=(DATA/'input'/doc.reference).resolve()
        if not p.is_relative_to((DATA/'input'/'documents').resolve()) or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=doc.sha256:
            raise ValueError('Document reference or integrity mismatch')
    workers=[WorkerResult.model_validate_json((folder/f'{w}.json').read_text(encoding='utf8')) for w in WORKERS]
    if [w.worker_id for w in workers]!=WORKERS: raise ValueError('Invalid worker registry')
    findings=[f for w in workers for f in w.findings]
    complete=all(w.status!='INCONCLUSIVE' for w in workers)
    decision='REJECT' if any(f.hard_block for f in findings) else 'REVIEW' if findings or not complete else 'ACCEPT'
    return Diagnostic(inspection_id='INS-'+req.request_id,request_id=req.request_id,request_sha256=digest(req),decision=decision,human_review_required=decision!='ACCEPT',inspection_complete=complete,plan=[{'step':w,'depends_on': [] if w in ['W01','W02','W05'] else ['W02'] if w=='W03' else ['W03'] if w=='W04' else ['W02','W03']} for w in WORKERS],workers=workers,triggered_policies=sorted({f.policy_reference for f in findings}),explanation={'ACCEPT':'No flagged findings in synthetic replay; not a real authorization.','REVIEW':'Anomaly or missing evidence requires human review.','REJECT':'At least one mandatory synthetic policy was violated.'}[decision])
