"""Read-only local data access. Caller identity must come from trusted host authentication."""
import sqlite3
from pathlib import Path
from contextlib import closing
DB=Path(__file__).resolve().parents[1]/'data/banking_database/tunance.sqlite3'
class BankingData:
 def __init__(self, authenticated_user_id, as_of='2026-11-28', db=DB):
  self.user=authenticated_user_id; self.as_of=as_of; self.db=Path(db)
 def _query(self,sql,args=()):
  with closing(sqlite3.connect(self.db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
   c.row_factory=sqlite3.Row; c.execute('PRAGMA query_only=ON'); return [dict(x) for x in c.execute(sql,args)]
 def authorize(self,account_id,operation,amount_millimes=None):
  rows=self._query('SELECT * FROM grants WHERE user_id=? AND account_id=? AND operation=? AND revoked=0 AND valid_from<=? AND valid_until>=?',(self.user,account_id,operation,self.as_of,self.as_of))
  if not rows: return {'authorized':False,'reason':'NO_ACTIVE_GRANT'}
  r=rows[0]
  if operation=='transfer' and (not isinstance(amount_millimes,int) or amount_millimes<=0 or amount_millimes>r['max_amount_millimes']): return {'authorized':False,'reason':'INVALID_OR_EXCESS_AMOUNT','grant_id':r['grant_id']}
  return {'authorized':True,'grant_id':r['grant_id'],'requires_approval':bool(r['requires_approval'])}
 def _read(self,account_id):
  if not self.authorize(account_id,'read_account')['authorized']: raise PermissionError('Resource access denied')
 def accounts(self):
  return self._query('SELECT a.* FROM accounts a JOIN grants g ON g.account_id=a.account_id WHERE g.user_id=? AND g.operation=\'read_account\' AND g.revoked=0 AND g.valid_from<=? AND g.valid_until>=?',(self.user,self.as_of,self.as_of))
 def transaction_history(self,account_id):
  self._read(account_id); return self._query('SELECT * FROM transactions WHERE account_id=? AND substr(occurred_at,1,10)<? ORDER BY occurred_at,transaction_id',(account_id,self.as_of))
 def balance(self,account_id):
  self._read(account_id); r=self._query('SELECT * FROM daily_balances WHERE account_id=? AND day<? ORDER BY day DESC LIMIT 1',(account_id,self.as_of)); return r[0] if r else None
 def beneficiaries(self,account_id):
  self._read(account_id); return self._query('SELECT * FROM beneficiaries WHERE account_id=? AND verified_at<=?',(account_id,self.as_of))
 def sessions(self): return self._query('SELECT * FROM sessions WHERE user_id=? AND substr(started_at,1,10)<? ORDER BY started_at',(self.user,self.as_of))
 def interactions(self): return self._query('SELECT * FROM interactions WHERE user_id=? AND substr(occurred_at,1,10)<? ORDER BY occurred_at',(self.user,self.as_of))
 def devices(self): return self._query('SELECT * FROM devices WHERE user_id=? AND registered_at<=?',(self.user,self.as_of))
 def invoice(self,account_id,reference):
  self._read(account_id); return self._query('SELECT i.*,p.state AS po_state,d.state AS delivery_state FROM invoices i JOIN purchase_orders p ON p.po_id=i.po_id JOIN delivery_notes d ON d.delivery_id=i.delivery_id WHERE i.account_id=? AND i.invoice_reference=? AND i.issued_at<=?',(account_id,reference,self.as_of))
 def approvals(self,account_id,reference):
  self._read(account_id); return self._query('SELECT p.* FROM payment_approvals p JOIN invoices i ON i.invoice_id=p.invoice_id WHERE i.account_id=? AND i.invoice_reference=? AND p.approved_at<=?',(account_id,reference,self.as_of))
 def employment(self): return self._query('SELECT * FROM employment_records WHERE user_id=? AND valid_from<=?',(self.user,self.as_of))
 def documents(self,account_id):
  self._read(account_id); return self._query('SELECT * FROM document_registry WHERE account_id=? AND issued_at<=?',(account_id,self.as_of))
