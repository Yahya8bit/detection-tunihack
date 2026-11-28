"""Six live workers and evidence-grounded interpretation."""
import time
from tunance.fixture_engine import ROOT,DATA,WORKERS,digest
from tunance.schemas import Request,Diagnostic
from tunance.orchestrator.graph import run
from tunance.report_generator import generate_report

def inspect(req:Request,ctx=None,*,model_call=None)->Diagnostic:
    start=time.perf_counter();s,runtime=run(req,ctx,model_call);workers=s['workers'];findings=[f for w in workers for f in w.findings];decision=s['decision'];solver=s['solver']; byid={f.finding_id:f for f in findings}
    priority=solver['interpretation']['priority_ids']; ordered=priority+[i for i in byid if i not in priority]
    explanations=[{'finding_id':i,'category':byid[i].category,'severity':byid[i].severity,'explanation':byid[i].explanation,'policy_reference':byid[i].policy_reference,'hard_block':byid[i].hard_block,'source':byid[i].source,'evidence':byid[i].evidence} for i in ordered]
    customer={'ACCEPT':'Your request passed the applicable security checks. The bank must still authorize execution.','REVIEW':'Your request requires further verification before it can proceed.','REJECT':'Your request has been declined by the security inspection. Contact your bank if you believe this is an error.'}[decision]
    diagnostic = Diagnostic(inspection_id='INS-'+digest(req)[:16],request_id=req.request_id,request_sha256=digest(req),mode='hybrid_live',policy_version='tunance-live-3',decision=decision,human_review_required=decision!='ACCEPT',inspection_complete=s['complete'],plan=[{'step':'W01','depends_on':[]},{'step':'W05','depends_on':[]},{'step':'W02','depends_on':['W05']},{'step':'W03','depends_on':['W05']},{'step':'W04','depends_on':['W05']},{'step':'W06','depends_on':['W05','W02']},{'step':'solver','depends_on':WORKERS}],workers=workers,triggered_policies=sorted({f.policy_reference for f in findings}),explanation=f'{decision}: '+('; '.join(f'{f.finding_id} {f.category}' for f in findings) or 'No finding in applicable implemented checks')+'. Inspection only; no execution permission.',orchestration={'runtime':runtime,'elapsed_ms':round((time.perf_counter()-start)*1000,2),**solver},report={'findings':explanations,'correlations':solver['interpretation']['correlations'],'limitations':['Historical ledger is not live available funds.','Detection thresholds are heuristic.','Inspection is not execution authorization.']},customer_response={'status':'ACCEPT' if decision=='ACCEPT' else 'DECLINE' if decision=='REJECT' else 'PENDING_REVIEW','message':customer})
    diagnostic.report = generate_report(diagnostic)
    return diagnostic
