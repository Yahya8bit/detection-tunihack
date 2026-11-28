"""Generate new API narratives from saved worker diagnostics, no worker rerun."""
import argparse,json,os
from pathlib import Path
from tunance.report_generator import write_report
from tunance.schemas import Diagnostic

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=Path('data/test_end_to_end/results'));p.add_argument('--output',type=Path,default=Path('data/test_end_to_end/reports_llm'));p.add_argument('--case');p.add_argument('--reuse',action='store_true',help='Reuse only existing v2 narratives; no API call');a=p.parse_args()
    from dotenv import load_dotenv
    load_dotenv(Path.cwd()/'.env')
    if not a.reuse and (os.getenv('TUNANCE_LLM_ENABLED','').lower()!='true' or os.getenv('TUNANCE_ALLOW_EXTERNAL_METADATA','').lower()!='true'):
        p.error('Enable TUNANCE_LLM_ENABLED and TUNANCE_ALLOW_EXTERNAL_METADATA for authorized synthetic data.')
    files=[a.input] if a.input.is_file() else sorted(a.input.glob('*.json'));rows=[]
    for f in files:
        if f.name=='summary.json' or (a.case and f.stem!=a.case):continue
        d=Diagnostic.model_validate_json(f.read_text(encoding='utf-8-sig'));r=write_report(d,a.output,f.stem,refresh=not a.reuse);i=r['report_inference'];ok=r['report_status']=='generated';rows.append({'case':f.stem,'decision':r['decision'],'passed':ok,'report_status':r['report_status'],'inference':i});print(f'{f.stem}: {r["decision"]} | {i.get("mode")} | {"PASS" if ok else "FAIL"} | {i.get("error") or ""} {i.get("error_detail") or ""}')
    if rows:(a.output/'summary.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    print(f'{sum(x["passed"] for x in rows)}/{len(rows)} live AI reports generated in {a.output}');return int(not rows or not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
