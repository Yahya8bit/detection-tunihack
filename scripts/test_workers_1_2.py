import json
from tunance.engine import inspect,DATA
from scripts.fixture_host import context_for
from tunance.schemas import Request

def main():
 base=DATA/'test_workers_1_2'; rows=[]
 for p in sorted((base/'requests').glob('*.json')):
  req=Request.model_validate_json(p.read_text(encoding='utf8')); result=inspect(req,context_for(req)); expected=json.loads((base/'expected'/p.name).read_text()); actual={w.worker_id:w.status for w in result.workers[:2]}; hard=any(f.hard_block for w in result.workers[:2] for f in w.findings); ok=all(actual[k]==expected[k] for k in actual) and not(expected['must_not_hard_block'] and hard)
  (base/'results'/p.name).write_text(result.model_dump_json(indent=2),encoding='utf8'); rows.append({'case':p.stem,'expected':expected,'actual':actual,'hard_block':hard,'passed':ok}); print(p.stem,actual,'PASS' if ok else 'FAIL')
 (base/'results'/'summary.json').write_text(json.dumps(rows,indent=2),encoding='utf8'); print(f'{sum(r["passed"] for r in rows)}/{len(rows)} passed'); return 0 if all(r['passed'] for r in rows) else 1
if __name__=='__main__': raise SystemExit(main())
