"""Dependency-aware graph. Threaded fallback is explicit and intended for offline testing."""
from typing import TypedDict
from concurrent.futures import ThreadPoolExecutor
import time, os
from tunance.schemas import WorkerResult
from tunance.workers.live import w01,w02
from tunance.workers.financial import w03,w04,w05,w06,skipped,Report
from .solver import interpret

class State(TypedDict,total=False):
    req:object;ctx:object;first:object;auth:object;bank:object;allowed:bool;doc_allowed:bool
    second:object;third:object;fourth:object;sixth:object;workers:list;decision:str;complete:bool;solver:dict;model_call:object

def timed(name,fn):
    start=time.perf_counter()
    try: result=fn()
    except Exception as exc:
        if name in ('W01','W02'):result=WorkerResult(worker_id=name,name=name,status='INCONCLUSIVE',method='Worker failure: '+type(exc).__name__,checks=[],findings=[])
        else:result=skipped(name,'Worker failure: '+type(exc).__name__)
    result.checks.append({'type':'execution_metrics','latency_ms':round((time.perf_counter()-start)*1000,2)})
    return result

def prompt(s):return {'first':timed('W01',lambda:w01(s['req']))}
def auth(s):
    start=time.perf_counter();req,ctx=s['req'],s['ctx']
    try:
        a,bank,allowed=w05(req,ctx);doc_allowed=bank is not None
        if bank is not None:
            for d in req.documents:
                rows=bank._query('SELECT account_id FROM document_registry WHERE document_id=? OR sha256=?',(d.document_id,d.sha256))
                if (d.reference,d.sha256,d.kind) not in ctx.allowed_documents or any(row['account_id']!=req.requested_operation.account_id for row in rows):doc_allowed=False
            if not doc_allowed:
                r=Report('W05');r.check('unauthorized_document_access',False,True,{'table':'document_registry'},ok=False,hard=True,policy='AUTH-002');extra=r.finish();extra.findings[0].finding_id=f'W05-F{len(a.findings)+1:03}';a.findings.extend(extra.findings);a.checks.extend(extra.checks);a.status='FLAGGED';allowed=False
    except Exception as exc:a,bank,allowed,doc_allowed=skipped('W05','Authorization failure: '+type(exc).__name__),None,False,False
    a.checks.append({'type':'execution_metrics','latency_ms':round((time.perf_counter()-start)*1000,2)})
    return {'auth':a,'bank':bank,'allowed':allowed,'doc_allowed':doc_allowed}
def document(s):
    req=s['req'];return {'second':timed('W02',lambda:w02(req) if s['doc_allowed'] else WorkerResult(worker_id='W02',name='Document Security',status='INCONCLUSIVE' if req.documents else 'NOT_APPLICABLE',method='No trusted document access',checks=[],findings=[]))}
def transaction(s):return {'third':timed('W03',lambda:w03(s['req'],s['bank'],s['ctx']) if s['allowed'] else skipped('W03','Operation authorization not established'))}
def behavior(s):return {'fourth':timed('W04',lambda:w04(s['req'],s['bank'],s['ctx']) if s['bank'] is not None else skipped('W04','Trusted resource access not established'))}
def consistency(s):return {'sixth':timed('W06',lambda:w06(s['req'],s['bank'],s['ctx'],s['second']) if s['allowed'] else skipped('W06','Operation authorization not established'))}
def collect(s):
    req=s['req'];workers=[s[k].model_copy(deep=True) for k in ('first','second','third','fourth','auth','sixth')]
    for w in workers:
        for c in w.checks:c.pop('extracted_text',None)
    fs=[f for w in workers for f in w.findings];mandatory={'W01','W04','W05'}|({'W02'} if req.documents else set())|({'W03'} if req.requested_operation.type=='transfer' else set())|({'W06'} if req.requested_operation.type!='read_account' else set())
    complete=all(w.status!='INCONCLUSIVE' and (w.worker_id not in mandatory or w.status!='NOT_APPLICABLE') for w in workers)
    decision='REJECT' if any(f.hard_block for f in fs) else 'REVIEW' if fs or not complete or req.checkpoint!='pre_execution' else 'ACCEPT'
    return {'workers':workers,'decision':decision,'complete':complete}
def solve(s):return {'solver':interpret(s['workers'],s['decision'],s.get('model_call'),inspection_complete=s['complete'],checkpoint=s['req'].checkpoint)}

def build_graph():
    from langgraph.graph import StateGraph,START,END
    g=StateGraph(State)
    for n,f in [('W01',prompt),('W05',auth),('W02',document),('W03',transaction),('W04',behavior),('W06',consistency),('collect',collect),('solver',solve)]:g.add_node(n,f)
    g.add_edge(START,'W01');g.add_edge(START,'W05')
    for n in ('W02','W03','W04'):g.add_edge('W05',n)
    g.add_edge('W02','W06');g.add_edge(['W01','W03','W04','W06'],'collect');g.add_edge('collect','solver');g.add_edge('solver',END)
    return g.compile()

def offline(s):
    with ThreadPoolExecutor(max_workers=3) as pool:
        for f in [pool.submit(prompt,s),pool.submit(auth,s)]:s.update(f.result())
        for f in [pool.submit(document,s),pool.submit(transaction,s),pool.submit(behavior,s)]:s.update(f.result())
        s.update(consistency(s));s.update(collect(s));s.update(solve(s))
    return s

def run(req,ctx,model_call=None):
    state={'req':req,'ctx':ctx,'model_call':model_call}
    if os.getenv('TUNANCE_GRAPH_RUNTIME')=='offline':return offline(state),'offline_threads'
    # Explicitly disable automatic full-state tracing (raw financial information).
    from langsmith import tracing_context
    with tracing_context(enabled=False):return build_graph().invoke(state,config={'max_concurrency':4}),'langgraph'
