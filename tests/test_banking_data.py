import unittest,sqlite3
from tunance.banking_data import BankingData,DB
class DataTests(unittest.TestCase):
 def test_integrity(self):
  with sqlite3.connect(DB) as c:
   self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok'); self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
   for aid,opening,closing in c.execute('SELECT account_id,opening_balance_millimes,balance_millimes FROM accounts'):
    bal=opening
    for direction,amount,after in c.execute('SELECT direction,amount_millimes,balance_after_millimes FROM transactions WHERE account_id=? ORDER BY occurred_at,transaction_id',(aid,)):
     bal+=amount if direction=='credit' else -amount; self.assertEqual(bal,after)
    self.assertEqual(bal,closing)
 def test_access(self):
  a=BankingData('USER-02'); self.assertEqual(len(a.accounts()),1); self.assertTrue(a.authorize('ACC-PP-2081','read_account')['authorized']); self.assertFalse(a.authorize('ACC-CT-1042','read_account')['authorized'])
  with self.assertRaises(PermissionError): a.transaction_history('ACC-CT-1042')
  self.assertFalse(a.authorize('ACC-PP-2081','transfer',6000000)['authorized']); self.assertFalse(BankingData('USER-02','2027-01-01').authorize('ACC-PP-2081','read_account')['authorized'])
 def test_invoice(self):
  a=BankingData('USER-01'); i=a.invoice('ACC-CT-1042','2026/1187')[0]; p=a.approvals('ACC-CT-1042','2026/1187')[0]; self.assertEqual(i['ttc_millimes'],p['amount_millimes']); self.assertEqual(i['rib'],p['rib']); self.assertTrue(a.authorize('ACC-CT-1042','transfer',1190000)['requires_approval'])
 def test_cutoff(self): self.assertTrue(all(x['occurred_at'][:10]<'2026-06-01' for x in BankingData('USER-03','2026-06-01').transaction_history('ACC-PP-2082')))
if __name__=='__main__': unittest.main()
