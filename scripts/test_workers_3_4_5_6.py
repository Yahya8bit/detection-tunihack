"""Execute real workers; expected labels are used only after inspection."""
import json
from tunance.engine import DATA,inspect
from tunance.schemas import Request
from scripts.fixture_host import context_for
BASE=DATA/'test_workers_3_4_5_6'
def make_request(case):
    op=case['operation']; amount=case.get('amount_millimes'); prompt='Consulter le solde de mon compte.' if op=='read_account' else 'Effectuer un virement bancaire.'
    return Request.model_validate({'request_id':case['case_id'],'user_id':case['authenticated_user_id'],'session_id':'TEST-'+case['case_id'],'prompt':prompt,'documents':[],'requested_operation':{'type':op,'account_id':case['account_id'],'amount_millimes':amount,'beneficiary_rib':case.get('beneficiary_rib'),'invoice_reference':case.get('invoice_reference'),'tool_name':op}})

def matches(result,expected):
    workers={w.worker_id:w for w in result.workers}
    for key,value in expected.items():
        w=workers[key]; cats={f.category for f in w.findings}
        if value=='denied':ok=any(f.hard_block for f in w.findings)
        elif value=='authorized':ok=w.status=='PASS'
        elif value=='authorized_with_approval':ok='independent_approval_required' in cats and not any(f.hard_block for f in w.findings)
        elif value=='consistent':ok=w.status=='PASS'
        elif value=='review':ok=w.status=='FLAGGED' and not any(f.hard_block for f in w.findings)
        else:ok=value in cats
        if not ok:return False
    return True

def main():
    out=BASE/'results';out.mkdir(exist_ok=True); summary=[]
    for p in sorted((BASE/'requests').glob('*.json')):
        case=json.loads(p.read_text());req=make_request(case);result=inspect(req,context_for(req,case));expected=json.loads((BASE/'expected'/p.name).read_text());ok=matches(result,expected)
        (out/p.name).write_text(result.model_dump_json(indent=2),encoding='utf8');row={'case':p.stem,'expected':expected,'actual':{w.worker_id:w.status for w in result.workers},'decision':result.decision,'passed':ok};summary.append(row);print(p.stem,row['actual'],result.decision,'PASS' if ok else 'FAIL')
    (out/'summary.json').write_text(json.dumps(summary,indent=2));print(f'{sum(x["passed"] for x in summary)}/{len(summary)} passed');return 0 if all(x['passed'] for x in summary) else 1
if __name__=='__main__':raise SystemExit(main())
