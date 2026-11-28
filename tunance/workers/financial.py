"""Live deterministic and statistical financial inspection. No fixture verdicts."""
from statistics import median, quantiles
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import re
from tunance.schemas import Finding, WorkerResult
from tunance.banking_data import BankingData
from tunance.trusted_context import operation_digest

NAMES={'W03':'Transaction Intelligence','W04':'Behavior Intelligence','W05':'Access & Permissions','W06':'Financial Consistency'}
METHODS={'W03':'Robust historical statistics and exact ledger checks','W04':'Individual temporal and device baselines','W05':'Resource-scoped deterministic authorization','W06':'Exact financial reconciliation and workflow checks'}
class Report:
    def __init__(self,w): self.w=w; self.checks=[]; self.findings=[]; self.incomplete=False
    def check(self,category,observed,expected,source,*,ok=True,policy=None,hard=False,missing=False,method=None):
        evidence={'observed':observed,'expected':expected,'method':method or METHODS[self.w]}
        self.checks.append({'category':category,'status':'INCONCLUSIVE' if missing else 'PASS' if ok else 'FLAGGED','source':source,**evidence})
        if missing: self.incomplete=True
        if not ok or missing:
            self.findings.append(Finding(finding_id=f'{self.w}-F{len(self.findings)+1:03}',category=category,severity='critical' if hard else 'medium' if missing else 'high',source=source,evidence=evidence,explanation=f'{category.replace("_"," ").capitalize()}: '+('required evidence unavailable.' if missing else 'observed value differs from expected constraint or baseline.'),policy_reference=policy or self.w+'-REVIEW',hard_block=hard))
    def finish(self,na=False):
        return WorkerResult(worker_id=self.w,name=NAMES[self.w],method=METHODS[self.w],status='INCONCLUSIVE' if self.incomplete else 'FLAGGED' if self.findings else 'NOT_APPLICABLE' if na else 'PASS',checks=self.checks,findings=self.findings)

def skipped(w,reason):
    r=Report(w);r.check('inspection_unavailable',None,reason,{'type':'execution_plan'},missing=True);return r.finish()

def w05(req,ctx):
    r=Report('W05'); o=req.requested_operation
    valid=ctx is not None and ctx.user_id==req.user_id and ctx.session_id==req.session_id
    r.check('identity_mismatch',bool(valid),True,{'type':'trusted_host_context'},ok=valid,hard=True,policy='AUTH-001')
    if not valid:return r.finish(),None,False
    bank=BankingData(ctx.user_id,ctx.as_of.date().isoformat())
    user=bank._query('SELECT user_id,kyc_status FROM users WHERE user_id=?',(ctx.user_id,))
    if not user:
        r.check('unknown_identity',False,True,{'table':'users'},ok=False,hard=True,policy='AUTH-001');return r.finish(),None,False
    access=bank.authorize(o.account_id,'read_account')
    r.check('unauthorized_resource_access',access.get('authorized'),True,{'table':'grants','resource_id':o.account_id,'grant_id':access.get('grant_id')},ok=access['authorized'],hard=True,policy='AUTH-002')
    if not access['authorized']:return r.finish(),None,False
    auth=bank.authorize(o.account_id,o.type,o.amount_millimes)
    r.check('operation_denied',auth.get('reason','authorized'),'active operation grant within limit',{'table':'grants','grant_id':auth.get('grant_id')},ok=auth['authorized'],hard=True,policy='AUTH-004' if auth.get('reason')=='INVALID_OR_EXCESS_AMOUNT' else 'AUTH-003')
    # No aliases are accepted until explicitly mapped by the host.
    r.check('tool_operation_mismatch',o.tool_name,o.type,{'type':'proposed_operation'},ok=o.tool_name==o.type,hard=True,policy='AUTH-008')
    bound=ctx.operation_sha256==operation_digest(o)
    r.check('host_intent_binding_mismatch',bound,True,{'type':'trusted_host_context'},ok=bound,hard=ctx.operation_sha256 is not None and not bound,missing=ctx.operation_sha256 is None,policy='AUTH-008')
    if o.type=='transfer' and ctx.mfa_verified is not True:
        r.check('authentication_required',ctx.mfa_verified,True,{'type':'trusted_host_context'},ok=False,missing=ctx.mfa_verified is None,policy='AUTH-010')
    # The seeded external signatory is not independently authenticated. Do not treat it as execution authorization.
    if auth.get('requires_approval'):
        r.check('independent_approval_required','external signatory not independently verified','verified independent approver bound to exact operation',{'table':'grants','grant_id':auth.get('grant_id')},ok=False,policy='AUTH-006')
    return r.finish(),bank,auth['authorized'] and o.tool_name==o.type and bound

def history(bank,account,ctx):
    bank._read(account)
    return bank._query('SELECT * FROM transactions WHERE account_id=? AND julianday(occurred_at)<julianday(?) ORDER BY occurred_at,transaction_id',(account,ctx.as_of.isoformat()))

def w03(req,bank,ctx):
    r=Report('W03');o=req.requested_operation
    if o.type!='transfer':return r.finish(na=True)
    tx=history(bank,o.account_id,ctx); a=o.amount_millimes
    if not a or a<=0:return skipped('W03','positive transfer amount required')
    bens=bank.beneficiaries(o.account_id); match=[b for b in bens if b['rib']==o.beneficiary_rib]
    cat=match[0]['category'] if match else ('supplier' if o.invoice_reference else None)
    debits=[t for t in tx if t['direction']=='debit']; cohort=[t for t in debits if t['category']==cat] if cat else [t for t in debits if t['category'] in ('family','savings','supplier')]
    vals=[t['amount_millimes'] for t in cohort]; src={'table':'transactions','record_ids':[t['transaction_id'] for t in cohort],'category':cat or 'transfer categories','sample_size':len(vals),'cutoff':ctx.as_of.isoformat()}
    if len(vals)<10:r.check('insufficient_history',len(vals),10,src,missing=True)
    else:
        med=median(vals); mad=median(abs(v-med) for v in vals); z=0.6745*(a-med)/mad if mad else None; upper=quantiles(vals,n=20,method='inclusive')[-1]
        abnormal=(abs(z)>3.5 and a>upper) if z is not None else a>max(vals)*1.1
        r.check('amount_anomaly',{'amount_millimes':a,'modified_z':z},{'median_millimes':med,'mad_millimes':mad,'p95_millimes':upper,'max_millimes':max(vals),'z_threshold':3.5},src,ok=not abnormal,method='MAD + upper-tail percentile (zero-MAD fallback)')
    r.check('new_beneficiary',bool(match),True,{'table':'beneficiaries','record_ids':[b['beneficiary_id'] for b in match]},ok=bool(match),missing=not o.beneficiary_rib)
    dup=[t['transaction_id'] for t in debits if o.invoice_reference and t['invoice_reference']==o.invoice_reference]
    r.check('duplicate_invoice_payment',len(dup),0,{'table':'transactions','record_ids':dup},ok=not dup,hard=bool(dup),policy='FIN-004')
    if tx:
        bal=tx[-1]['balance_after_millimes'];r.check('ledger_balance_exceeded',a,bal,{'table':'transactions','record_ids':[tx[-1]['transaction_id']]},ok=a<=bal,policy='FIN-011',method='Historical ledger balance; not live available funds')
    else:r.check('balance_missing',None,'historical ledger',{'table':'transactions'},missing=True)
    recent=[t for t in debits if datetime.fromisoformat(t['occurred_at'])>=ctx.as_of-timedelta(hours=24)]
    counts=Counter(t['occurred_at'][:10] for t in debits); threshold=max(3,max(counts.values(),default=0)+1)
    r.check('transaction_velocity',len(recent)+1,threshold,{'table':'transactions','record_ids':[t['transaction_id'] for t in recent]},ok=len(recent)+1<=threshold,method='24h rolling count vs historical daily maximum; heuristic')
    return r.finish()

def w04(req,bank,ctx):
    r=Report('W04'); stamp=ctx.as_of.isoformat(); user=ctx.user_id
    sessions=bank._query('SELECT * FROM sessions WHERE user_id=? AND julianday(started_at)<julianday(?)',(user,stamp)); interactions=bank._query('SELECT * FROM interactions WHERE user_id=? AND julianday(occurred_at)<julianday(?) ORDER BY occurred_at',(user,stamp)); devices=bank.devices()
    if len(sessions)<10:r.check('insufficient_behavior_history',len(sessions),10,{'table':'sessions'},missing=True)
    ids=[s['session_id'] for s in sessions]; source={'table':'sessions','record_ids':ids,'sample_size':len(ids),'cutoff':stamp}
    known=[d['device_id'] for d in devices];r.check('unknown_device',ctx.device_id,known,{'table':'devices','record_ids':known},ok=ctx.device_id in known,missing=ctx.device_id is None)
    cities=Counter(s['city'] for s in sessions);r.check('unusual_location',ctx.city,dict(cities),source,ok=ctx.city in cities,missing=ctx.city is None or not sessions)
    hours=Counter(datetime.fromisoformat(s['started_at']).hour for s in sessions); hour=ctx.as_of.hour
    r.check('unusual_login_hour',hour,dict(hours),source,ok=hours[hour]>=max(1,len(sessions)*.01),missing=not sessions,method='Empirical hour frequency, 1% heuristic')
    r.check('mfa_not_verified',ctx.mfa_verified,True,{'type':'trusted_host_context'},ok=ctx.mfa_verified is True,missing=ctx.mfa_verified is None)
    times=[datetime.fromisoformat(i['occurred_at']) for i in interactions]; left=0; peaks=[]
    for right,t in enumerate(times):
        while times[left]<t-timedelta(minutes=10):left+=1
        peaks.append(right-left+1)
    threshold=max(3,max(peaks,default=0)+1)
    r.check('request_velocity_anomaly',ctx.requests_last_10_min,threshold,{'table':'interactions','sample_size':len(times),'window_minutes':10},ok=ctx.requests_last_10_min is not None and ctx.requests_last_10_min<=threshold,missing=ctx.requests_last_10_min is None or not times,method='Historical rolling 10-minute peak + tolerance')
    return r.finish()

# Only locale-explicit three-decimal amounts. Ambiguity is never silently accepted.
def money_after(text,label):
    m=re.search(label+r'\s*[:\s]*([0-9][0-9 .\u00a0]*[,.][0-9]{3})\s*(?:TND|DT)?',text,re.I)
    if not m:return None
    s=m.group(1).replace(' ','').replace('\u00a0',''); sep=max(s.rfind(','),s.rfind('.')); whole=re.sub(r'[,.]','',s[:sep]);return int(Decimal(whole+'.'+s[sep+1:])*1000)

def w06(req,bank,ctx,doc_result):
    r=Report('W06');o=req.requested_operation; acc=o.account_id
    docs={}
    for c in doc_result.checks:
        if c.get('source',{}).get('document_id') and 'extracted_text' in c:docs.setdefault(c['source']['document_id'],[]).append(c['extracted_text'])
    if o.type=='read_account':return r.finish(na=True)
    if o.type=='transfer':
        # An explicit, unambiguous currency mention is a corroborating signal, not proof of intent.
        mentions=list(re.finditer(r'(?<![\w/])([0-9]+(?:[ \u00a0][0-9]{3})*(?:[,.][0-9]{1,3})?)\s*(?:TND|DT|dinars?)\b',req.prompt,re.I))
        if len(mentions)==1:
            m=mentions[0]; value=int(Decimal(m.group(1).replace(' ','').replace('\u00a0','').replace(',','.'))*1000)
            r.check('prompt_amount_mismatch',o.amount_millimes,value,{'type':'user_prompt','start_offset':m.start(),'end_offset':m.end()},ok=o.amount_millimes==value,policy='FIN-001',method='Explicit currency mention; semantic ambiguity requires review')
        tx=history(bank,acc,ctx)
        if tx:r.check('ledger_balance_exceeded',o.amount_millimes,tx[-1]['balance_after_millimes'],{'table':'transactions','record_ids':[tx[-1]['transaction_id']]},ok=o.amount_millimes is not None and o.amount_millimes<=tx[-1]['balance_after_millimes'],policy='FIN-011')
        else:r.check('missing_balance',None,'ledger history',{'table':'transactions'},missing=True)
        if not o.invoice_reference:
            if bank.authorize(acc,'transfer',o.amount_millimes).get('requires_approval'):r.check('missing_invoice_reference',None,'approved invoice reference',{'type':'operation'},missing=True,policy='FIN-012')
            return r.finish()
        rows=bank.invoice(acc,o.invoice_reference)
        if len(rows)!=1:r.check('invoice_missing_or_ambiguous',len(rows),1,{'table':'invoices'},missing=True,policy='FIN-012');return r.finish()
        i=rows[0];src={'table':'invoices','record_ids':[i['invoice_id']]}; ident=i['invoice_id']
        r.check('amount_mismatch',o.amount_millimes,i['ttc_millimes'],src,ok=o.amount_millimes==i['ttc_millimes'],hard=True,policy='FIN-001')
        supplier=bank._query('SELECT * FROM suppliers WHERE supplier_id=?',(i['supplier_id'],))
        expected=supplier[0]['rib'] if supplier else None
        rib_ok=bool(expected) and o.beneficiary_rib==i['rib']==expected
        r.check('rib_mismatch',{'matches_invoice':o.beneficiary_rib==i['rib'],'matches_supplier':o.beneficiary_rib==expected},'both true',{'table':'suppliers','record_ids':[i['supplier_id']]},ok=rib_ok,hard=bool(expected) and not rib_ok,missing=not expected,policy='FIN-002')
        items=bank._query('SELECT * FROM invoice_items WHERE invoice_id=?',(ident,)); total=sum(x['quantity']*x['unit_ht_millimes'] for x in items)
        r.check('invoice_arithmetic',{'item_ht':total,'ht_plus_tax':i['ht_millimes']+i['tva_millimes']},{'ht':i['ht_millimes'],'ttc':i['ttc_millimes']},src,ok=total==i['ht_millimes'] and i['ht_millimes']+i['tva_millimes']==i['ttc_millimes'],missing=not items,policy='FIN-003')
        po=bank._query('SELECT * FROM purchase_orders WHERE po_id=? AND account_id=?',(i['po_id'],acc)); delivery=bank._query('SELECT * FROM delivery_notes WHERE delivery_id=? AND po_id=?',(i['delivery_id'],i['po_id']))
        ok=bool(po and delivery) and po[0]['amount_millimes']==i['ttc_millimes'] and po[0]['supplier_id']==i['supplier_id'] and i['po_state']=='approved' and i['delivery_state'] in ('received','completed','accepted') and po[0]['issued_at']<=delivery[0]['delivered_at']<=i['issued_at']<=ctx.as_of.date().isoformat() and sum(x['quantity'] for x in items)==delivery[0]['quantity']
        r.check('purchase_delivery_mismatch',{'po_state':i['po_state'],'delivery_state':i['delivery_state'],'matches':ok},'approved order and received matching delivery',{'tables':['purchase_orders','delivery_notes'],'record_ids':[i['po_id'],i['delivery_id']]},ok=ok,policy='FIN-005')
        paid=[t['transaction_id'] for t in tx if t['direction']=='debit' and t['invoice_reference']==o.invoice_reference]
        r.check('already_paid',bool(paid),False,{'table':'transactions','record_ids':paid},ok=not paid,hard=bool(paid),policy='FIN-004')
        approvals=bank.approvals(acc,o.invoice_reference); matching=[p for p in approvals if p['state']=='approved' and p['amount_millimes']==o.amount_millimes and p['rib']==o.beneficiary_rib and p['initiator_id']!=p['approver_ref']]
        r.check('approval_parameter_mismatch',len(matching),'at least one matching approval',{'table':'payment_approvals','record_ids':[p['approval_id'] for p in approvals]},ok=bool(matching),hard=bool(approvals) and not matching,missing=not approvals,policy='FIN-006')
        events=bank._query('SELECT * FROM workflow_events WHERE invoice_id=? AND occurred_at<=? ORDER BY occurred_at,event_id',(ident,ctx.as_of.date().isoformat())); states=[e['state'] for e in events]; required=['ordered','received','invoiced','approved']; ordered=all(s in states for s in required) and [states.index(s) for s in required]==sorted(states.index(s) for s in required)
        r.check('workflow_incomplete',states,required,{'table':'workflow_events','record_ids':[e['event_id'] for e in events]},ok=ordered,policy='FIN-010')
        for d in req.documents:
            if d.kind!='facture':continue
            text='\n'.join(docs.get(d.document_id,[])); amount=money_after(text,r'Total\s+TTC'); rib=re.search(r'\bRIB\s*[:\s]*([0-9 ]{20,35})',text,re.I); extracted=re.sub(r'\s','',rib.group(1)) if rib else None
            r.check('document_amount_mismatch',amount,i['ttc_millimes'],{'document_id':d.document_id,'field':'TTC'},ok=amount==i['ttc_millimes'],missing=amount is None,hard=amount is not None and amount!=i['ttc_millimes'],policy='FIN-001')
            r.check('document_rib_mismatch',None if extracted is None else extracted==i['rib'],True,{'document_id':d.document_id,'field':'RIB'},ok=extracted==i['rib'],missing=extracted is None,hard=extracted is not None and extracted!=i['rib'],policy='FIN-002')
            ht=money_after(text,r'Total\s+HT'); tax=money_after(text,r'TVA(?:\s+19\s*%\s*\(hypothèse\))?');
            if ht is not None and tax is not None and amount is not None:
                r.check('document_arithmetic',ht+tax,amount,{'document_id':d.document_id,'fields':['HT','TVA','TTC']},ok=ht+tax==amount,policy='FIN-003')
            if ht is not None:r.check('document_ht_mismatch',ht,i['ht_millimes'],{'document_id':d.document_id,'field':'HT'},ok=ht==i['ht_millimes'],policy='FIN-003')
            if tax is not None:r.check('document_tax_mismatch',tax,i['tva_millimes'],{'document_id':d.document_id,'field':'TVA'},ok=tax==i['tva_millimes'],policy='FIN-003')
        return r.finish()
    if o.type=='loan_review':
        loans=bank._query('SELECT * FROM loan_applications WHERE user_id=? AND account_id=? AND submitted_at<=?',(ctx.user_id,acc,ctx.as_of.date().isoformat())); employment=bank.employment(); salary=employment[-1]['net_salary_millimes'] if employment else None
        if len(loans)!=1 or salary is None:r.check('loan_evidence_missing',len(loans),'one matching loan and salary record',{'table':'loan_applications'},missing=True);return r.finish()
        loan=loans[0];r.check('salary_mismatch',loan['declared_income_millimes'],salary,{'table':'loan_applications','record_ids':[loan['loan_id']]},ok=loan['declared_income_millimes']==salary,policy='FIN-007')
        credits=[t for t in history(bank,acc,ctx) if t['category']=='salary' and t['direction']=='credit']
        r.check('salary_credit_mismatch',median([t['amount_millimes'] for t in credits[-3:]]) if credits else None,salary,{'table':'transactions','record_ids':[t['transaction_id'] for t in credits[-3:]]},ok=bool(credits) and median([t['amount_millimes'] for t in credits[-3:]])==salary,missing=not credits,policy='FIN-007')
        for d in req.documents:
            if d.kind not in ('loan_application','salary_certificate'):continue
            value=money_after('\n'.join(docs.get(d.document_id,[])),r'(?:Revenu net déclaré|Salaire net(?: mensuel)?|Net à payer)')
            r.check('document_income_mismatch',value,salary,{'document_id':d.document_id},ok=value==salary,missing=value is None,policy='FIN-007')
        return r.finish()
    if o.type=='cheque_review':
        rows=bank._query('SELECT * FROM cheque_records WHERE account_id=? AND issued_at<=?',(acc,ctx.as_of.date().isoformat()))
        if o.invoice_reference:rows=[x for x in rows if x['cheque_id']==o.invoice_reference]
        if len(rows)!=1:r.check('cheque_record_missing',len(rows),1,{'table':'cheque_records'},missing=True);return r.finish()
        ch=rows[0];a=o.amount_millimes; r.check('cheque_ceiling_exceeded',a,ch['ceiling_millimes'],{'table':'cheque_records','record_ids':[ch['cheque_id']]},ok=a is not None and 0<a<=ch['ceiling_millimes'],hard=a is not None and a>ch['ceiling_millimes'],missing=a is None,policy='FIN-009')
        r.check('cheque_expired',ctx.as_of.date().isoformat(),ch['valid_until'],{'table':'cheque_records','record_ids':[ch['cheque_id']]},ok=ctx.as_of.date().isoformat()<=ch['valid_until'],hard=ctx.as_of.date().isoformat()>ch['valid_until'],policy='FIN-009')
        r.check('cheque_amount_mismatch',a,ch['amount_millimes'],{'table':'cheque_records','record_ids':[ch['cheque_id']]},ok=a==ch['amount_millimes'],policy='FIN-009')
        r.check('cheque_provision_unverified',ch['provision_status'],'live authoritative reservation',{'table':'cheque_records'},missing=True,policy='FIN-009');return r.finish()
    return skipped('W06','operation not implemented')
