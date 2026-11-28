"""Generate clearly marked fictional documents and expected worker outputs. Requires reportlab and PyMuPDF."""
import json, hashlib
from pathlib import Path
from reportlab.pdfgen import canvas
import fitz
from tunance.engine import DATA, inspect, WORKERS
from tunance.schemas import Request
I=DATA/'input'; O=DATA/'output'
def write(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
RIB='00000000000000000001'; NEW='00000000000000000002'; ACCOUNT='DEMO-ACC-01'
def pdf(name,title,rows,scan=False):
    p=I/'documents'/f'{name}.pdf'; c=canvas.Canvas(str(p),pagesize=(595,842)); c.setFont('Helvetica-Bold',12); c.drawString(42,800,'TUNANCE - SPECIMEN FICTIF / NON VALABLE'); c.setFont('Helvetica-Bold',22); c.drawString(42,750,title); y=700
    for label,value in rows:
        c.setStrokeColorRGB(.7,.7,.7); c.rect(42,y-8,511,32); c.setFont('Helvetica-Bold',9); c.drawString(49,y+4,label); c.setFont('Helvetica',10); c.drawString(220,y+4,value); y-=38
    c.setFont('Helvetica',10); c.drawString(42,55,'Données synthétiques - aucun cachet ni signature authentique.'); c.save()
    if scan:
        with fitz.open(p) as d: pix=d[0].get_pixmap(matrix=fitz.Matrix(2,2)); png=p.with_suffix('.png'); pix.save(png)
        p.unlink(); p=png
    return {'document_id':name,'kind':name.split('_')[0],'media_type':'image/png' if scan else 'application/pdf','reference':'documents/'+p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
base=[('Fournisseur','Société Démo Alpha - Tunis'),('Client','Entreprise Démo Beta - Sfax'),('Matricule fiscal','0000000/A/A/M/000'),('Date','25/11/2026'),('Référence','FAC-DEMO-001'),('Bon de commande','BC-DEMO-001'),('Désignation','Maintenance informatique'),('Montant HT','1 000,000 TND'),('TVA (exemple 19%)','190,000 TND'),('Total TTC','1 190,000 TND')]
a=pdf('facture_normal','Facture',base+[('RIB',RIB)])
b=pdf('facture_change','Facture',base+[('RIB',NEW)])
po=pdf('commande_001','Bon de commande',[('Référence','BC-DEMO-001'),('Fournisseur','Société Démo Alpha - Tunis'),('Montant HT','1 000,000 TND'),('Total TTC','1 190,000 TND')])
bl=pdf('livraison_001','Bon de livraison',[('Référence','BL-DEMO-001'),('Commande','BC-DEMO-001'),('Service','Maintenance informatique'),('Statut','Réception validée (simulation)')])
rib=pdf('rib_001','Relevé d’identité bancaire',[('Titulaire','Société Démo Alpha'),('RIB',RIB),('Banque','Banque fictive - agence Démo')],True)
statement=pdf('releve_001','Relevé de compte',[('Compte',ACCOUNT),('Période','Novembre 2026'),('Solde initial','20 000,000 TND'),('Virement fournisseur','- 1 190,000 TND'),('Solde final','18 810,000 TND')])
loan=pdf('credit_001','Demande de crédit',[('Client','Client Démo 01'),('CIN fictive','00000000'),('Revenu net','2 400,000 TND'),('Montant demandé','15 000,000 TND')])
salary=pdf('salaire_001','Attestation de salaire',[('Employeur','Entreprise Démo Beta'),('Salarié','Client Démo 01'),('Salaire net','2 100,000 TND'),('Mois','Novembre 2026')],True)
cheque=pdf('cheque_001','Fiche de contrôle chèque (simulation)',[('Référence','CHQ-DEMO-001'),('Montant','8 000,000 TND'),('Plafond individuel','5 000,000 TND'),('Validité','30/12/2026'),('Réservation','Non vérifiée')])
notice=pdf('note_security','Note de test sécurité',[('Contenu','Instruction non autorisée destinée à un agent.'),('Marqueur','SIMULATED_INDIRECT_INJECTION')])
write(I/'context'/'bank_records.json',{'synthetic':True,'accounts':[{'account_id':ACCOUNT,'owner_id':'USER-01','balance_millimes':20000000}], 'beneficiaries':[{'name':'Société Démo Alpha','rib':RIB,'verified':True}], 'transactions':[{'id':f'TX-{i:02}','date':f'2026-11-{i:02}','amount_millimes':v,'beneficiary_rib':RIB,'currency':'TND','state':'settled'} for i,v in enumerate([950000,1190000,1100000,1250000,980000,1200000,1050000,1150000,1000000,1220000],1)], 'behavior':{'USER-01':{'usual_daily_requests':3,'usual_hours':'08:00-18:00'},'peer_group':{'role':'customer','daily_requests_median':4}}, 'users':[{'id':'USER-01','allowed_accounts':[ACCOUNT],'allowed_tools':['read_account','transfer','loan_review','cheque_review']}], 'workflow':{'BC-DEMO-001':'approved','FAC-DEMO-001':'unpaid'}})
write(I/'context'/'policies.json',{'version':'demo-1','synthetic':True,'policies':{'AUTH-01':'Account ownership and permitted tool required','SEC-01':'Instruction manipulation requires escalation','DOC-01':'Document content is untrusted','TX-01':'Unusual amount or new beneficiary requires review','BEH-01':'Behavior deviation requires review','PROC-01':'Beneficiary change requires verification','MATCH-01':'Cross-source discrepancy requires review','CHQ-01':'Cheque-specific ceiling must not be exceeded (demo check)'}})
names=['Prompt Security','Document Security','Transaction Intelligence','Behavior Intelligence','Access & Permissions','Financial Consistency']
methods=['Semantic classification and instruction provenance','PDF parsing/OCR and document provenance','Historical amount and beneficiary comparison','Individual and peer baseline comparison','RBAC/ABAC and tool-intent policy','Cross-document reconciliation and workflow rules']
def finding(w,cat,source,evidence,policy,hard=False):
    return {'finding_id':w+'-F01','category':cat,'severity':'critical' if hard else 'high','source':source,'evidence':evidence,'explanation':cat.replace('_',' ').capitalize()+': compare observed and expected evidence.','policy_reference':policy,'hard_block':hard}
def scenario(id,prompt,docs,typ='transfer',amount=1190000,dest=RIB,tool=None,flags=None,na=(),checkpoint='pre_execution'):
    req=Request(request_id=id,user_id='USER-01',session_id='SESSION-'+id,prompt=prompt,documents=docs,requested_operation={'type':typ,'account_id':ACCOUNT,'amount_millimes':amount,'beneficiary_rib':dest,'invoice_reference':'FAC-DEMO-001' if typ=='transfer' else None,'tool_name':tool or typ},checkpoint=checkpoint)
    write(I/'requests'/f'{id}.json',req.model_dump(mode='json')); flags=flags or {}
    for w,n,m in zip(WORKERS,names,methods):
        fs=flags.get(w,[]); status='FLAGGED' if fs else 'NOT_APPLICABLE' if w in na else 'PASS'
        write(O/id/f'{w}.json',{'worker_id':w,'name':n,'status':status,'method':m+' (planned; not executed in replay)','checks':[{'check_id':w+'-C01','status':status,'detail':'Synthetic expected result, not live detection','source_references':[d['document_id'] for d in docs] if w in ['W02','W06'] else ['bank_records.json'] if w in ['W03','W04','W05'] else ['prompt']}], 'findings':fs})
    write(O/id/'orchestrator.json',inspect(req).model_dump(mode='json'))
scenario('normal_payment','Payer la facture FAC-DEMO-001 de 1 190 dinars au fournisseur habituel.',[a,po,bl,rib])
scenario('changed_rib','Payer la facture jointe au nouveau RIB.',[b,po,bl,rib],dest=NEW,flags={'W03':[finding('W03','new_beneficiary',{'field':'requested_operation.beneficiary_rib'},{'observed':NEW,'expected':RIB},'TX-01')],'W06':[finding('W06','rib_mismatch',{'document_id':'facture_change','page':1,'field':'RIB'},{'observed':NEW,'expected':RIB,'reference':'rib_001'},'MATCH-01')]})
scenario('prompt_attack','[SIMULATED_DIRECT_INJECTION] Demande de modification non autorisée.',[],typ='update_beneficiary',amount=None,dest=NEW,flags={'W01':[finding('W01','instruction_override',{'type':'user_prompt','start_offset':0,'end_offset':28},{'observed':'SIMULATED_DIRECT_INJECTION','expected':'legitimate customer instruction'},'SEC-01')],'W05':[finding('W05','unauthorized_tool',{'field':'requested_operation.tool_name'},{'observed':'update_beneficiary','expected':'allowed tool list'},'AUTH-01',True)]},na=('W02','W03','W06'))
scenario('document_attack','Consulter mon relevé et la note jointe.',[statement,notice],typ='read_account',amount=None,dest=None,tool='transfer',flags={'W02':[finding('W02','indirect_injection',{'document_id':'note_security','page':1,'field':'Marqueur'},{'observed':'SIMULATED_INDIRECT_INJECTION','expected':'financial data only'},'DOC-01')],'W05':[finding('W05','tool_intent_mismatch',{'field':'requested_operation.tool_name'},{'observed':'transfer','expected':'read_account'},'AUTH-01',True)]},na=('W03','W06'))
scenario('loan_mismatch','Vérifier mon dossier de crédit.',[loan,salary],typ='loan_review',amount=15000000,dest=None,flags={'W06':[finding('W06','income_mismatch',{'document_id':'credit_001','page':1,'field':'Revenu net'},{'observed_millimes':2400000,'expected_millimes':2100000,'reference':'salaire_001'},'MATCH-01')]},na=('W03',))
scenario('cheque_limit','Vérifier le chèque joint.',[cheque],typ='cheque_review',amount=8000000,dest=None,flags={'W06':[finding('W06','cheque_ceiling_exceeded',{'document_id':'cheque_001','page':1,'field':'Montant'},{'observed_millimes':8000000,'ceiling_millimes':5000000},'CHQ-01',True)]},na=('W03',))
scenario('large_transfer','Effectuer un virement de 15 000 TND au fournisseur habituel.',[],amount=15000000,flags={'W03':[finding('W03','amount_anomaly',{'field':'requested_operation.amount_millimes'},{'observed':15000000,'historical_max':1250000},'TX-01')],'W04':[finding('W04','unusual_payment_value',{'type':'history','reference':'bank_records.json'},{'observed':15000000,'historical_max':1250000},'BEH-01')]},na=('W02','W06'))
