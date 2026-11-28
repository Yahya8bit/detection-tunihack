from pathlib import Path
import sqlite3,random,json,datetime as dt,hashlib
ROOT=Path(__file__).resolve().parents[1]/'data/banking_database'
START=dt.date(2025,12,1); END=dt.date(2026,11,27)
def generate():
 rng=random.Random(426); target=ROOT/'tunance.sqlite3'; tmp=ROOT/'building.sqlite3'; tmp.unlink(missing_ok=True)
 c=sqlite3.connect(tmp); c.executescript((ROOT/'schema.sql').read_text(encoding="utf-8"))
 def add(table,*v): c.execute(f'INSERT INTO {table} VALUES ({",".join("?" for _ in v)})',v)
 e=json.loads((ROOT/'source/entities.json').read_text(encoding="utf-8")); accounts=e['accounts']; users=e['users']; suppliers=e['beneficiaries']; start=str(START)
 add('organizations','ORG-01','Atlas Conditionnement du Sahel SARL','Route de Tunis km 10, Sakiet Ezzit, Sfax 3021','1864932/Z/A/M/000')
 for i,(u,a) in enumerate(zip(users,accounts)):
  uid=u['id']; aid=a['account_id']; income=[3600000,1850000,2850000][i]; employer=[u['employer'],u['employer'],'Carthage Solutions Numériques SARL'][i]
  add('users',uid,u['name'],u['city'],['Responsable financier','Comptable','Ingénieur logiciel'][i],u['role'],income,u['cin_fixture'],'verified_fixture')
  add('employment_records',uid,employer,income,start)
  opening=[85000000,6500000,6500000][i]; add('accounts',aid,uid if i else None,None if i else 'ORG-01',a['rib'],'TND',opening,opening)
  for op in ['read_account','transfer','loan_review','cheque_review'] if i else ['read_account','transfer','cheque_review']:
   add('grants',f'G-{i}-{op}',uid,aid,op,start,'2026-12-31',20000000 if i==0 else 5000000, int(i==0 and op=='transfer'),0)
  for j,platform in enumerate(['Android','Windows']): add('devices',f'DEV-{i}-{j}',uid,platform,start)
  for j,(name,cat) in enumerate([('STEG','utilities'),('SONEDE','utilities'),('Tunisie Telecom','telecom'),('Loyer résidence','rent'),('Virement familial','family'),('Carrefour Market','groceries'),('Monoprix','groceries'),('DAB','cash'),('Épargne','savings'),('Restaurant','food')]):
   if i: add('beneficiaries',f'B-{i}-{j}',aid,name,f'00099{i:02d}{j:013d}',cat,start)
 for j,s in enumerate(suppliers):
  add('suppliers',s['supplier_id'],s['name'],s['address'],s['matricule_fiscal'],s['rib']); add('beneficiaries',f'B-0-{j}',accounts[0]['account_id'],s['name'],s['rib'],'supplier',start)
 aid=accounts[0]['account_id']; uid=users[0]['id']; invoice_by_day={}
 # One linked supplier dossier per month plus the existing unpaid November invoice.
 for m in range(12):
  year=2025 if m==0 else 2026; month=12 if m==0 else m; day=dt.date(year,month,20); sid=suppliers[m%4]['supplier_id']; rib=suppliers[m%4]['rib']; ht=(1000+100*(m%4))*1000; vat=ht*19//100; total=ht+vat; inv=f'INV-{m:02d}'; po=f'BC-{year}-{m:03d}'; dl=f'BL-{year}-{m:03d}'; ref=f'{year}/{500+m}';
  add('purchase_orders',po,aid,sid,str(day-dt.timedelta(days=12)),total,'approved'); add('delivery_notes',dl,po,str(day-dt.timedelta(days=3)),2,'received'); add('invoices',inv,ref,po,dl,sid,aid,str(day-dt.timedelta(days=2)),ht,vat,total,rib,'paid'); add('invoice_items',inv+'-1',inv,'Prestations techniques',2,ht//2); add('payment_approvals',inv+'-A',inv,uid,'SIGNATAIRE-ENTREPRISE',str(day-dt.timedelta(days=1)),total,rib,'approved');
  for j,(d,state) in enumerate([(12,'ordered'),(3,'received'),(2,'invoiced'),(1,'approved'),(0,'paid')]): add('workflow_events',f'{inv}-E{j}',inv,str(day-dt.timedelta(days=d)),state,'SIGNATAIRE-ENTREPRISE' if state=='approved' else uid)
  invoice_by_day[day]=(total,m%4,ref)
 add('purchase_orders','BC-2026-084',aid,'S-101','2026-11-10',1190000,'approved'); add('delivery_notes','BL-2026-392','BC-2026-084','2026-11-24',2,'received'); add('invoices','INV-1187','2026/1187','BC-2026-084','BL-2026-392','S-101',aid,'2026-11-25',1000000,190000,1190000,suppliers[0]['rib'],'unpaid'); add('invoice_items','INV-1187-1','INV-1187','Maintenance réseau',2,500000); add('payment_approvals','APR-1187','INV-1187',uid,'SIGNATAIRE-ENTREPRISE','2026-11-26',1190000,suppliers[0]['rib'],'approved')
 for j,(day,state) in enumerate([('2026-11-10','ordered'),('2026-11-24','received'),('2026-11-25','invoiced'),('2026-11-26','approved')]): add('workflow_events',f'INV-1187-E{j}','INV-1187',day,state,'SIGNATAIRE-ENTREPRISE' if j==3 else uid)
 for d in json.loads((ROOT/'source/documents.json').read_text(encoding="utf-8")):
  p=ROOT/'source'/d['reference']; add('document_registry',d['document_id'],aid,d['kind'],'source/'+d['reference'],hashlib.sha256(p.read_bytes()).hexdigest(),'INV-1187',{'commande_001':'2026-11-10','livraison_001':'2026-11-24','rib_001':'2026-11-25','facture_normal':'2026-11-25'}[d['document_id']])
 for i in (1,2): add('loan_applications',f'LOAN-{i}',users[i]['id'],accounts[i]['account_id'],[0,15000000,25000000][i],[0,1850000,2850000][i],'2026-11-24','submitted')
 add('cheque_records','CHQ-01',aid,suppliers[1]['name'],'2026-11-01','2027-05-01',5000000,2400000,'reserved_fixture')
 for i,(u,a) in enumerate(zip(users,accounts)):
  uid=u['id']; aid=a['account_id']; bal=[85000000,6500000,6500000][i]; n=0; session_n=0
  for offset in range((END-START).days+1):
   day=START+dt.timedelta(days=offset); date=str(day); events=[]
   if day.day==1: events.append(('credit',[32000000,1850000,2850000][i],'Encaissement clients' if i==0 else 'Virement salaire',None,'business_revenue' if i==0 else 'salary',None))
   if i==0:
    if day.day in (5,12,26): events.append(('credit',rng.randint(2000,6500)*1000,'Encaissement clientèle',None,'business_revenue',None))
    if day in invoice_by_day:
     amount,j,ref=invoice_by_day[day]; events.append(('debit',amount,suppliers[j]['name'],f'B-0-{j}','supplier',ref))
    if day.day in (3,8,14,23):
     j=rng.randrange(4); events.append(('debit',rng.randint(1400,4600)*1000,suppliers[j]['name'],f'B-0-{j}','supplier',None))
    if day.day==28: events.append(('debit',12500000,'Virement groupé salaires',None,'payroll',None))
   else:
    fixed={2:(3,[0,480000,780000][i]),5:(2,49900),10:(0,rng.randint(45,110)*1000),15:(1,25000),24:(8,[0,100000,300000][i])}
    if day.day in fixed:
     j,amount=fixed[day.day]; events.append(('debit',amount,None,f'B-{i}-{j}',None,None))
    if rng.random()<.57:
     j=rng.choice([4,5,5,6,7,9]); amount=rng.randint(15,95)*1000; events.append(('debit',amount,None,f'B-{i}-{j}',None,None))
   for k,(direction,amount,name,bid,cat,ref) in enumerate(events):
    if bid: name,cat=c.execute('SELECT name,category FROM beneficiaries WHERE beneficiary_id=?',(bid,)).fetchone()
    if direction=='debit' and amount>bal: raise ValueError('insufficient generated funds')
    bal+=amount if direction=='credit' else -amount; n+=1; add('transactions',f'TX-{i}-{n:05}',aid,uid,f'{date}T{9+k:02}:15:00+01:00',direction,amount,name,bid,cat,'web' if i==0 else 'mobile',ref,bal)
   add('daily_balances',aid,date,bal)
   if rng.random()<[.85,.55,.72][i]:
    session_n+=1; ses=f'SES-{i}-{session_n:04}'; device=f'DEV-{i}-{0 if rng.random()<(.2 if i==0 else .85) else 1}'; hour=rng.randint(8,18) if i==0 else rng.randint(8,22); t=f'{date}T{hour:02}:00:00+01:00'; channel='mobile' if device.endswith('-0') else 'web'; add('sessions',ses,uid,device,t,f'{date}T{hour:02}:08:00+01:00',u['city'],channel,1)
    for j in range(rng.randint(1,4)):
     op='read_account'; iid=f'INT-{i}-{session_n:04}-{j}'; ts=f'{date}T{hour:02}:0{j+1}:00+01:00'; prompt,tool=rng.choice([('Quel est le solde de mon compte ?','get_balance'),('Afficher mes dernières opérations.','get_transaction_history'),('Je souhaite consulter mon relevé.','get_account_statement')]); add('interactions',iid,ses,uid,aid,ts,prompt,op,tool,'success'); add('access_events','EV-'+iid,iid,uid,aid,ts,'authorized')
  c.execute('UPDATE accounts SET balance_millimes=? WHERE account_id=?',(bal,aid))
 c.commit(); assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; assert not c.execute('PRAGMA foreign_key_check').fetchall(); c.close(); tmp.replace(target)
if __name__=='__main__': generate()
