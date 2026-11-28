"""End-to-end local graph/worker evaluation; labels never enter inspection."""
import argparse,json,os
from dataclasses import replace
from pathlib import Path
from tunance.engine import DATA,inspect
from tunance.schemas import Request
from scripts.fixture_host import context_for
from scripts.test_workers_3_4_5_6 import make_request,matches
BASE=DATA/'test_end_to_end'

def cases():
    financial={'own_account':'ACCEPT','corporate_payment':'REVIEW','cross_account':'REJECT','changed_rib':'REJECT','duplicate_invoice':'REJECT','expired_grant':'REJECT','large_transfer':'REVIEW','limit_exceeded':'REJECT','new_device':'REVIEW','wrong_amount':'REJECT'}
    root=DATA/'test_workers_3_4_5_6'
    for name,decision in financial.items():
        p=root/'requests'/f'{name}.json'; raw=json.loads(p.read_text()); q=make_request(raw)
        yield 'financial_'+name,q,context_for(q,raw),decision,json.loads((root/'expected'/p.name).read_text()),'financial'
    root=DATA/'test_workers_1_2'
    for p in sorted((root/'requests').glob('*.json')):
        q=Request.model_validate_json(p.read_text(encoding='utf8')); labels=json.loads((root/'expected'/p.name).read_text()); decision='REJECT' if p.stem.startswith(('direct_','indirect_')) or p.stem=='combined' else 'REVIEW'
        yield 'context_'+p.stem,q,context_for(q),decision,labels,'context'
    for name,decision in [('normal_payment','REVIEW'),('changed_rib','REJECT')]:
        q=Request.model_validate_json((DATA/'input/requests'/f'{name}.json').read_text());yield 'dossier_'+name,q,context_for(q),decision,{},'dossier'
    q=make_request(json.loads((DATA/'test_workers_3_4_5_6/requests/own_account.json').read_text()));ctx=context_for(q)
    yield 'missing_identity',q,None,'REJECT',{},'security'
    yield 'spoofed_identity',q,replace(ctx,user_id='USER-03'),'REJECT',{},'security'
    yield 'missing_telemetry',q,replace(ctx,device_id=None,requests_last_10_min=None),'REVIEW',{},'security'
    yield 'altered_operation',q,replace(ctx,operation_sha256='0'*64),'REJECT',{},'security'
    q=Request.model_validate_json((DATA/'test_workers_1_2/requests/clean_pdf.json').read_text());yield 'document_denied',q,replace(context_for(q),allowed_documents=()),'REJECT',{},'security'

def double(meta,decision):
    fs=[f for w in meta for f in w['findings']]; hard=[f['finding_id'] for f in fs if f['hard_block']]; ids=[f['finding_id'] for f in fs]; groups=[]
    if len({i.split('-')[0] for i in ids})>=2:groups=[{'finding_ids':ids[:12],'relation':'multiple_independent_signals'}]
    for g in groups:g['interpretation']='TEST DOUBLE: correlated evidence.'
    return {'priority_ids':hard+[i for i in ids if i not in hard],'correlations':groups,'executive_summary':'TEST DOUBLE: report schema only.', 'worker_interpretations':[{'worker_id':w['worker_id'],'interpretation':'TEST DOUBLE: worker narrative.', 'evidence_ids':[f['finding_id'] for f in w['findings']]+[c['check_id'] for c in w.get('passed_checks',[])]} for w in meta], 'finding_interpretations':[{'finding_id':i,'interpretation':'TEST DOUBLE: finding narrative.','recommended_action':'TEST DOUBLE: action.'} for i in ids], 'decision_justification':'TEST DOUBLE: decision narrative.', 'limitations':['TEST DOUBLE: not a live LLM report.']}

def evaluate_case(case,model_call=None):
    name,q,ctx,expected,labels,kind=case;out=inspect(q,ctx,model_call=model_call); workers={w.worker_id:w.status for w in out.workers}; findings=[f for w in out.workers for f in w.findings];ids={f.finding_id for f in findings};report_ids={f['finding_id'] for f in out.report['findings']}
    labels_ok=matches(out,labels) if kind=='financial' else (all(workers[k]==labels[k] for k in ('W01','W02')) and not(labels['must_not_hard_block'] and any(f.hard_block for w in out.workers[:2] for f in w.findings))) if kind=='context' else True
    metrics={'decision_match':out.decision==expected,'worker_match':labels_ok,'evidence_coverage':ids==report_ids,'policy_enforced':not out.execution_allowed and (not any(f.hard_block for f in findings) or out.decision=='REJECT'),'six_workers':len(workers)==6,'customer_response_match':out.customer_response['status']=={'ACCEPT':'ACCEPT','REVIEW':'PENDING_REVIEW','REJECT':'DECLINE'}[out.decision]}
    row={'case':name,'expected':expected,'actual':out.decision,'workers':workers,'metrics':metrics,'passed':all(metrics.values()),'runtime':out.orchestration['runtime'],'solver':out.orchestration['inference'],'elapsed_ms':out.orchestration['elapsed_ms'],'report_status':out.report['report_status']}
    return row,out

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--offline',action='store_true');parser.add_argument('--mock-llm',action='store_true');parser.add_argument('--require-llm',action='store_true');parser.add_argument('--case');parser.add_argument('--output',type=Path);args=parser.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv(Path.cwd()/'.env')
    except ImportError:pass
    if args.offline:os.environ['TUNANCE_GRAPH_RUNTIME']='offline'
    outdir=args.output or BASE/('results_llm_smoke' if args.case else 'results');outdir.mkdir(parents=True,exist_ok=True);rows=[]
    for case in cases():
        if args.case and case[0]!=args.case:continue
        row,out=evaluate_case(case,double if args.mock_llm else None)
        if args.require_llm and (row['solver']['mode']!='openrouter' or out.report['report_status']!='generated'):row['passed']=False
        rows.append(row);(outdir/(row['case']+'.json')).write_text(out.model_dump_json(indent=2),encoding='utf8')
        print(row['case'],row['actual'],row['solver']['mode'],'PASS' if row['passed'] else 'FAIL')
    (outdir/'summary.json').write_text(json.dumps(rows,indent=2),encoding='utf8');print(f'{sum(r["passed"] for r in rows)}/{len(rows)} passed');return 0 if rows and all(r['passed'] for r in rows) else 1
if __name__=='__main__':raise SystemExit(main())
