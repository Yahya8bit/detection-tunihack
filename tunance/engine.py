import json
from tunance.fixture_engine import ROOT, DATA, WORKERS, digest, inspect as replay
from tunance.schemas import Request, Diagnostic, WorkerResult
from tunance.workers.live import w01,w02

def inspect(req: Request) -> Diagnostic:
    # Fixed ReWOO-inspired plan: evidence collection then deterministic synthesis.
    workers=[w01(req),w02(req)]
    try:
        prior=replay(req)
        workers.extend(prior.workers[2:])
    except ValueError:
        for w in WORKERS[2:]:
            workers.append(WorkerResult(worker_id=w,name=w,status='INCONCLUSIVE',method='Not implemented for new requests',checks=[],findings=[]))
    findings=[f for w in workers for f in w.findings]
    complete=all(w.status!='INCONCLUSIVE' for w in workers)
    decision='REJECT' if any(f.hard_block for f in findings) else 'REVIEW' if findings or not complete else 'ACCEPT'
    return Diagnostic(inspection_id='INS-'+digest(req)[:16],request_id=req.request_id,request_sha256=digest(req),mode='hybrid_live',decision=decision,human_review_required=True,inspection_complete=complete,plan=[{'step':w,'depends_on':[]} for w in WORKERS]+[{'step':'solver','depends_on':WORKERS}],workers=workers,triggered_policies=sorted({f.policy_reference for f in findings}),explanation='Prototype only: W01/W02 live; W03-W06 fixture replay or unavailable. Never authorizes execution.')
