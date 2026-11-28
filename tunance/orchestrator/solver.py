"""One provider call generates the entire narrative; decision remains local."""
import json, os, time
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .report_payload import build_payload
from .report_prompt import SYSTEM_PROMPT

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')
class Correlation(Strict):
    finding_ids:list[str]=Field(min_length=2,max_length=30)
    relation:Literal['shared_policy','shared_category','multiple_independent_signals']
    interpretation:str=Field(min_length=1,max_length=2500)
class WorkerInterpretation(Strict):
    worker_id:str
    interpretation:str=Field(min_length=1,max_length=3000)
    evidence_ids:list[str]=Field(default_factory=list,max_length=100)
class FindingInterpretation(Strict):
    finding_id:str
    interpretation:str=Field(min_length=1,max_length=2500)
    recommended_action:str=Field(min_length=1,max_length=1500)
class Interpretation(Strict):
    priority_ids:list[str]=Field(default_factory=list)
    correlations:list[Correlation]=Field(default_factory=list,max_length=30)
    executive_summary:str=Field(min_length=1,max_length=4000)
    worker_interpretations:list[WorkerInterpretation]
    finding_interpretations:list[FindingInterpretation]
    decision_justification:str=Field(min_length=1,max_length=4000)
    limitations:list[str]=Field(default_factory=list,max_length=20)

def metadata(workers):return build_payload(workers,'REVIEW')[0]['workers']

class ReportValidationError(ValueError):
    """Only locally constructed, safe error messages belong in this exception."""


def error_details(exc):
    # Do not log raw provider responses, Pydantic inputs, or exception messages.
    if isinstance(exc, ReportValidationError):return str(exc)
    if isinstance(exc, ValidationError):
        known=set('priority_ids correlations executive_summary worker_interpretations finding_interpretations decision_justification limitations finding_ids relation interpretation worker_id evidence_ids finding_id recommended_action'.split())
        return '; '.join('.'.join(str(v) if isinstance(v,int) or v in known else '[field]' for v in e['loc'])+': '+e['type'] for e in exc.errors(include_input=False,include_context=False,include_url=False)[:12]) or 'Schema validation failed'
    if isinstance(exc,json.JSONDecodeError):return f'Invalid JSON at line {exc.lineno}, column {exc.colno}'
    if isinstance(exc,PermissionError):return 'External metadata export is disabled'
    if isinstance(exc,KeyError):return 'Required configuration or field is missing'
    status=getattr(exc,'status_code',None)
    if isinstance(status,int):return f'Provider HTTP {status}'
    return 'See error type and stage; raw exception omitted for confidentiality'


def validate(value,workers,meta=None):
    r=Interpretation.model_validate(value); fs={f.finding_id:f for w in workers for f in w.findings}
    def coverage(ids,expected,kind):
        missing=set(expected)-set(ids); unknown=set(ids)-set(expected); duplicates=len(ids)-len(set(ids))
        if missing or unknown or duplicates:
            raise ReportValidationError(f'{kind}: missing={",".join(sorted(missing)) or "none"}; unknown_count={len(unknown)}; duplicate_count={duplicates}')
    # The LLM must author one actual narrative for every worker and finding.
    coverage([x.finding_id for x in r.finding_interpretations],fs,'FINDING_NARRATIVE_COVERAGE')
    coverage([x.worker_id for x in r.worker_interpretations],[w.worker_id for w in workers],'WORKER_NARRATIVE_COVERAGE')
    for text in [r.executive_summary,r.decision_justification,*[x.interpretation for x in r.worker_interpretations],*[x.interpretation for x in r.finding_interpretations],*[x.recommended_action for x in r.finding_interpretations],*[x.interpretation for x in r.correlations]]:
        if not text.strip():raise ReportValidationError('EMPTY_NARRATIVE')
    # Priority is display metadata, not analytical prose. Derive missing order
    # from the LLM's finding narratives and always put blockers first locally.
    if not set(r.priority_ids)<=fs.keys():raise ReportValidationError('UNKNOWN_PRIORITY_REFERENCE')
    order=list(dict.fromkeys(r.priority_ids+[x.finding_id for x in r.finding_interpretations]))
    r.priority_ids=sorted(order,key=lambda i:not fs[i].hard_block)
    meta=meta if meta is not None else metadata(workers)
    for w in r.worker_interpretations:
        source=next(x for x in meta if x['worker_id']==w.worker_id); allowed={f['finding_id'] for f in source['findings']}|{c['check_id'] for c in source['passed_checks']}
        # Worker summaries need not repeat every ID: per-finding narratives
        # are independently mandatory. Never invent or silently replace citations.
        if not set(w.evidence_ids)<=allowed:raise ReportValidationError(f'WORKER_EVIDENCE_REFERENCE_MISMATCH: {w.worker_id}')
        w.evidence_ids=list(dict.fromkeys(w.evidence_ids))
    for c in r.correlations:
        ids=c.finding_ids
        if len(set(ids))!=len(ids) or not set(ids)<=fs.keys():raise ReportValidationError('UNKNOWN_OR_DUPLICATE_CORRELATION_REFERENCE')
        if c.relation=='shared_policy' and len({fs[i].policy_reference for i in ids})!=1:raise ReportValidationError('UNSUPPORTED_SHARED_POLICY')
        if c.relation=='shared_category' and len({fs[i].category for i in ids})!=1:raise ReportValidationError('UNSUPPORTED_SHARED_CATEGORY')
        if c.relation=='multiple_independent_signals' and len({i.split('-')[0] for i in ids})<2:raise ReportValidationError('CORRELATION_REQUIRES_MULTIPLE_WORKERS')
    return r

def interpret(workers,decision,model_call=None,*,inspection_complete=None,checkpoint=None):
    start=time.perf_counter(); fs=[f for w in workers for f in w.findings]
    fallback={'priority_ids':[f.finding_id for f in sorted(fs,key=lambda f:(not f.hard_block,{'critical':0,'high':1,'medium':2}[f.severity]))],'correlations':[]}
    info={'mode':'deterministic','model':None,'usage':{},'error':None,'error_detail':None,'stage':'configuration','prompt_version':'report-v2.2'}; result=fallback; aliases={}
    if model_call is not None or os.getenv('TUNANCE_LLM_ENABLED','false').lower()=='true':
        try:
            if model_call is None and os.getenv('TUNANCE_ALLOW_EXTERNAL_METADATA','false').lower()!='true':raise PermissionError('External metadata export not enabled')
            info['stage']='payload'
            payload,aliases=build_payload(workers,decision,inspection_complete,checkpoint); user=json.dumps(payload,ensure_ascii=True,separators=(',',':'),allow_nan=False)
            info['payload_chars']=len(user);info['system_prompt_chars']=len(SYSTEM_PROMPT)
            info['stage']='provider'
            if model_call is not None:raw=model_call(payload['workers'],decision);info['mode']='test_double'
            else:
                from openai import OpenAI
                model=os.environ['OPENROUTER_MODEL'];info['model']=model
                client=OpenAI(base_url='https://openrouter.ai/api/v1',api_key=os.environ['OPENROUTER_API_KEY'],timeout=float(os.getenv('TUNANCE_REPORT_TIMEOUT','75')),max_retries=0)
                # A disabled tracing context prevents raw financial state from being automatically exported.
                response=client.chat.completions.create(model=model,temperature=0,max_tokens=int(os.getenv('TUNANCE_REPORT_MAX_TOKENS','3500')),response_format={'type':'json_object'},messages=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':user}]);info['usage']=response.usage.model_dump() if response.usage else {};info['mode']='openrouter'
                info['stage']='response_parsing'
                info['finish_reason']=response.choices[0].finish_reason
                content=response.choices[0].message.content
                info['response_chars']=len(content) if isinstance(content,str) else 0
                if info['finish_reason']=='length':raise ReportValidationError('TRUNCATED_REPORT_RESPONSE')
                if not content:raise ReportValidationError('EMPTY_PROVIDER_RESPONSE')
                raw=json.loads(content)
            info['stage']='validation'
            result=validate(raw,workers,payload['workers']).model_dump()
            info['stage']='complete'
        except Exception as exc:
            info['mode']='fallback';info['error']=type(exc).__name__;info['error_detail']=error_details(exc);result=fallback
    info['latency_ms']=round((time.perf_counter()-start)*1000,2)
    return {'interpretation':result,'inference':info,'entity_aliases':aliases}
