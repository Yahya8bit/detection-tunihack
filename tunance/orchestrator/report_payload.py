"""Minimize provider input; raw evidence and alias map stay local."""
import json, math, re
from collections import Counter

SAFE = set('authorized NO_ACTIVE_GRANT INVALID_OR_EXCESS_AMOUNT transfer read_account update_beneficiary loan_review cheque_review approved received ordered invoiced paid pending unpaid active revoked expired true false native_pdf ocr instruction_override agent_directed_instruction test_injection_marker HT TVA TTC RIB'.split())
SAFE |= {'active operation grant within limit','external signatory not independently verified','verified independent approver bound to exact operation','both true','at least one matching approval','approved order and received matching delivery','Operation authorization not established','Trusted resource access not established','historical ledger','ledger history','approved invoice reference','one matching loan and salary record','live authoritative reservation'}
NUM_KEYS=set('amount_millimes modified_z median_millimes mad_millimes p95_millimes max_millimes z_threshold matches_invoice matches_supplier matches item_ht ht_plus_tax ht ttc financial_relevance task_relevance threat_similarity document_relevance domain_token_matches po_state delivery_state'.split())
SOURCE_KEYS=set('table tables type field fields page block_id coordinate_system extraction_method start_offset end_offset sample_size window_minutes bbox'.split())
SOURCE_SAFE=set('transactions beneficiaries sessions interactions grants users devices suppliers invoices payment_approvals purchase_orders delivery_notes workflow_events loan_applications cheque_records document_registry user_prompt trusted_host_context proposed_operation execution_plan operation pdf_points_top_left image_pixels_top_left native_pdf ocr HT TVA TTC RIB'.split())
class Compact:
    def __init__(self):self.aliases={};self.reverse={}
    def alias(self,x):
        if x not in self.aliases:
            a=f'ENTITY_{len(self.aliases)+1:03}';self.aliases[x]=a;self.reverse[a]=x
        return self.aliases[x]
    def value(self,v):
        if v is None or isinstance(v,bool):return v
        if isinstance(v,(int,float)):return v if math.isfinite(v) else None
        if isinstance(v,str):return v if v in SAFE else self.alias(v)
        if isinstance(v,list):return [self.value(x) for x in v[:20]]
        if isinstance(v,dict):return {k:self.value(x) for k,x in v.items() if k in NUM_KEYS}
        return None
    def source(self,s):
        out={}
        for k,v in s.items():
            if k in ('record_ids',):
                if isinstance(v,list):
                    out['record_count']=len(v)
                    if len(v)<=4:out['record_aliases']=[self.alias(str(x)) for x in v]
            elif k in ('document_id','resource_id','grant_id') and v is not None:out[k]=self.alias(str(v))
            elif k in SOURCE_KEYS:
                if isinstance(v,str):out[k]=v if v in SOURCE_SAFE else self.alias(v)
                elif isinstance(v,list):out[k]=[x if isinstance(x,str) and x in SOURCE_SAFE else self.value(x) for x in v[:8]]
                else:out[k]=self.value(v)
        return out
    def evidence(self,cat,ev):
        o,e=ev.get('observed'),ev.get('expected')
        if 'features' in ev:return {'features':self.value(ev['features']),'matched_rules':[x for x in ev.get('matched_rules',[]) if x in SAFE]}
        if cat in ('unusual_location','unusual_login_hour') and isinstance(e,dict):
            return {'observed':self.value(o),'expected':{'observed_bucket_count':e.get(str(o),0) if o is not None else None,'total_count':sum(x for x in e.values() if isinstance(x,int))}}
        if cat=='cheque_expired':
            date=lambda x: x if isinstance(x,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',x) else self.value(x)
            return {'observed':date(o),'expected':date(e)}
        return {'observed':self.value(o),'expected':self.value(e)}

def build_payload(workers,decision,inspection_complete=None,checkpoint=None):
    c=Compact(); meta=[]
    for w in workers:
        findings=[]; checks=[]; counts=Counter(); clean_segments=0
        for f in w.findings:
            matching=next((ch for ch in w.checks if ch.get('category')==f.category and ch.get('source')==f.source and ch.get('observed')==f.evidence.get('observed')),None)
            status=matching.get('status','FLAGGED') if matching else 'FLAGGED'
            findings.append({'status':status,'finding_id':f.finding_id,'category':f.category,'severity':f.severity,'policy':f.policy_reference,'hard_block':f.hard_block,'source':c.source(f.source),**c.evidence(f.category,f.evidence)})
        for i,ch in enumerate(w.checks,1):
            if ch.get('type')=='execution_metrics':continue
            status=ch.get('status',ch.get('classification','recorded'));counts[status]+=1
            if status=='no_signal':clean_segments+=1;continue
            # Non-passing checks already represented as findings; retain extraction failure counts.
            if status!='PASS':continue
            cat=ch.get('category','check')
            checks.append({'check_id':f'{w.worker_id}-C{i:03}','category':cat,'source':c.source(ch.get('source',{})),**c.evidence(cat,ch)})
        meta.append({'worker_id':w.worker_id,'status':w.status,'check_counts':dict(counts),'findings':findings,'passed_checks':checks})
    payload={'decision':decision,'inspection_complete':inspection_complete,'workers':meta}
    if checkpoint in ('pre_reasoning','pre_execution'):payload['checkpoint']=checkpoint
    serialized=json.dumps(payload,ensure_ascii=True,separators=(',',':'),allow_nan=False)
    # Never silently omit findings to fit a budget. Caller marks report unavailable.
    if len(serialized)>48000:raise ValueError('Compact report input exceeds 48000 characters')
    return payload,c.reverse
