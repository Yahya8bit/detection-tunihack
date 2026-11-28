"""LLM-authored analytical narrative, lossless local evidence appendix, safe renderer."""
import json
from pathlib import Path
from html import escape
from tunance.schemas import Diagnostic
from tunance.orchestrator.solver import interpret,validate,error_details

VERSION='2.2'
def as_diag(d):return d if isinstance(d,Diagnostic) else Diagnostic.model_validate(d)

def generate_report(diagnostic,*,refresh=False,model_call=None):
    d=as_diag(diagnostic); solver=d.orchestration
    if refresh or model_call is not None:
        solver=interpret(d.workers,d.decision,model_call,inspection_complete=d.inspection_complete)
    info=dict(solver.get('inference',{})); raw=solver.get('interpretation',{}); mode=info.get('mode','deterministic'); narrative=None
    if mode in ('openrouter','test_double') and info.get('prompt_version') in ('report-v2','report-v2.1','report-v2.2'):
        try:narrative=validate(raw,d.workers).model_dump()
        except Exception as exc:
            mode='invalid_report';info.update(stage='render_validation',error=type(exc).__name__,error_detail=error_details(exc))
    fs={f.finding_id:f.model_dump(mode='json') for w in d.workers for f in w.findings}; order=narrative['priority_ids'] if narrative else list(fs)
    # Narrative must be authored by API (or explicitly marked test double), never synthesized from templates.
    fi={x['finding_id']:x for x in narrative['finding_interpretations']} if narrative else {}; wi={x['worker_id']:x for x in narrative['worker_interpretations']} if narrative else {}
    return {'version':VERSION,'classification':'CONFIDENTIAL — INTERNAL SECURITY REPORT','inspection_id':d.inspection_id,'request_id':d.request_id,'decision':d.decision,'execution_allowed':False,'inspection_complete':d.inspection_complete,'report_status':'generated' if narrative and mode=='openrouter' else 'mock_only' if narrative else 'unavailable','report_inference':{**info,'mode':mode},'executive_summary':narrative['executive_summary'] if narrative else None,'decision_justification':narrative['decision_justification'] if narrative else None,'findings':[{**fs[i],**{k:v for k,v in fi.get(i,{}).items() if k!='finding_id'}} for i in order],'worker_sections':[{**w.model_dump(mode='json'),'interpretation':wi.get(w.worker_id,{}).get('interpretation'),'evidence_ids':wi.get(w.worker_id,{}).get('evidence_ids',[])} for w in d.workers],'correlations':narrative['correlations'] if narrative else [],'blocking_findings':[i for i in order if fs[i]['hard_block']],'limitations':narrative['limitations'] if narrative else [],'system_constraints':['Historical ledger is not live available funds.','Thresholds and similarity metrics are heuristic.','Inspection is not execution authorization.','AI narrative is structurally validated, not independently fact-checked.'],'triggered_policies':d.triggered_policies,'entity_aliases':solver.get('entity_aliases',{}),'customer_response':d.customer_response,'orchestration_runtime':d.orchestration.get('runtime'),'inspection_elapsed_ms':d.orchestration.get('elapsed_ms')}

def render_text(r):
    lines=[r['classification'],f"TUNANCE | {r['inspection_id']} | {r['decision']}",f"Narrative status: {r['report_status']}", *([f"Inference failure: {r['report_inference'].get('stage')} / {r['report_inference'].get('error')} / {r['report_inference'].get('error_detail')}"] if r['report_status']=='unavailable' else []), '',r['executive_summary'] or 'No validated AI narrative available. Original diagnostic evidence follows.','', 'DECISION JUSTIFICATION',r['decision_justification'] or 'Unavailable','', 'WORKER INTERPRETATIONS']
    for w in r['worker_sections']:lines.extend([f"{w['worker_id']} | {w['name']} | {w['status']}",w['interpretation'] or 'Unavailable', 'Evidence IDs: '+', '.join(w['evidence_ids'])])
    lines+=['','FINDINGS']
    for f in r['findings']:lines.extend([f"{f['finding_id']} | {f['category']} | {f['severity']} | {f['policy_reference']} | blocking={f['hard_block']}",f.get('interpretation','Unavailable'),f.get('recommended_action','Unavailable')])
    lines+=['','CORRELATIONS']+[', '.join(c['finding_ids'])+' — '+c['interpretation'] for c in r['correlations']]+['','LIMITATIONS']+r['limitations']+r['system_constraints']+['','ORIGINAL EVIDENCE APPENDIX',json.dumps({'workers':r['worker_sections'],'entity_aliases':r['entity_aliases'],'inference':r['report_inference']},ensure_ascii=False,indent=2)]
    return '\n'.join(lines)+'\n'

def render_html(r):
    h=lambda x:escape(str(x)); raw=lambda x:'<pre>'+h(json.dumps(x,ensure_ascii=False,indent=2))+'</pre>'
    parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Tunance AI diagnostic</title><style>body{font:16px system-ui;line-height:1.55;max-width:1000px;margin:32px auto;padding:0 20px;background:#f4f7fa;color:#173047}header,article,details{background:white;padding:20px;margin:12px 0;border:1px solid #d9e3eb;border-radius:8px}header{border-top:5px solid #08766d}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;background:#edf2f6;padding:12px}h2{margin-top:30px}summary{cursor:pointer;font-weight:bold}small{color:#526579}p{white-space:pre-wrap;overflow-wrap:anywhere}</style><body>']
    parts+=['<header><small>'+h(r['classification'])+'</small><h1>Tunance | AI security diagnostic</h1><h2>'+h(r['decision'])+'</h2><small>Report status: '+h(r['report_status'])+' · '+h(r['inspection_id'])+'</small><p>'+h(r['executive_summary'] or 'No validated AI narrative available. Original diagnostic evidence follows.')+'</p></header>','<h2>Decision justification</h2><article><p>'+h(r['decision_justification'] or 'Unavailable')+'</p></article><h2>Worker interpretations</h2>']
    for w in r['worker_sections']:
        parts+=['<article><h3>'+h(w['worker_id']+' — '+w['name']+' | '+w['status'])+'</h3><p>'+h(w['interpretation'] or 'Unavailable')+'</p><small>'+h(', '.join(w['evidence_ids']))+'</small><details><summary>Original worker checks and findings</summary>'+raw({'checks':w['checks'],'findings':w['findings']})+'</details></article>']
    parts+=['<h2>Prioritized findings</h2>']
    for f in r['findings']:
        parts+=['<article><small>'+h(f['finding_id']+' | '+f['severity']+' | '+f['policy_reference']+' | blocking='+str(f['hard_block']))+'</small><h3>'+h(f['category'])+'</h3><p>'+h(f.get('interpretation','Unavailable'))+'</p><p><b>Recommended action:</b> '+h(f.get('recommended_action','Unavailable'))+'</p><details><summary>Original evidence</summary>'+raw({'source':f['source'],'evidence':f['evidence']})+'</details></article>']
    parts+=['<h2>Correlations</h2>']+['<article><small>'+h(', '.join(c['finding_ids']))+'</small><p>'+h(c['interpretation'])+'</p></article>' for c in r['correlations']]
    parts+=['<h2>Limitations</h2><ul>']+['<li>'+h(x)+'</li>' for x in r['limitations']+r['system_constraints']]+['</ul><details><summary>Local entity alias legend (confidential)</summary>'+raw(r['entity_aliases'])+'</details><details><summary>Provider usage and latency</summary>'+raw(r['report_inference'])+'</details></body></html>']
    return ''.join(parts)

def write_report(diagnostic,output_dir,stem,*,refresh=False,model_call=None):
    if not stem or Path(stem).name!=stem or stem in {'.','..'}:raise ValueError('Invalid stem')
    r=generate_report(diagnostic,refresh=refresh,model_call=model_call);out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    for ext,content in [('json',json.dumps(r,ensure_ascii=False,indent=2)),('txt',render_text(r)),('html',render_html(r)),('customer.json',json.dumps(r['customer_response'],ensure_ascii=False,indent=2))]:
        (out/f'{stem}.{ext}').write_text(content,encoding='utf8')
    return r
