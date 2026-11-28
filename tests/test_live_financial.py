import json,unittest
from dataclasses import replace
from datetime import datetime
from tunance.engine import inspect,DATA
from tunance.schemas import Request
from scripts.test_workers_3_4_5_6 import make_request,matches,BASE
from scripts.fixture_host import context_for

class LiveFinancialTests(unittest.TestCase):
    def case(self,name):
        d=json.loads((BASE/'requests'/f'{name}.json').read_text());q=make_request(d);return q,context_for(q,d)
    def worker(self,result,w):return next(x for x in result.workers if x.worker_id==w)
    def test_cases(self):
        for p in (BASE/'requests').glob('*.json'):
            with self.subTest(case=p.stem):
                req,ctx=self.case(p.stem);out=inspect(req,ctx);self.assertTrue(matches(out,json.loads((BASE/'expected'/p.name).read_text())));self.assertFalse(out.execution_allowed)
    def test_no_trusted_identity(self):
        req,_=self.case('own_account');out=inspect(req);self.assertEqual(out.decision,'REJECT');self.assertEqual(self.worker(out,'W03').status,'INCONCLUSIVE')
    def test_spoofed_user(self):
        req,ctx=self.case('own_account');out=inspect(req,replace(ctx,user_id='USER-03'));self.assertEqual(out.decision,'REJECT')
    def test_modified_tool_parameters(self):
        req,ctx=self.case('corporate_payment');req.requested_operation.amount_millimes=1300000;out=inspect(req,ctx);self.assertEqual(out.decision,'REJECT');self.assertIn('host_intent_binding_mismatch',[x.category for x in self.worker(out,'W05').findings]);self.assertEqual(self.worker(out,'W06').status,'INCONCLUSIVE')
    def test_missing_telemetry(self):
        req,ctx=self.case('own_account');out=inspect(req,replace(ctx,device_id=None,requests_last_10_min=None));self.assertEqual(out.decision,'REVIEW');self.assertEqual(self.worker(out,'W04').status,'INCONCLUSIVE')
    def test_cross_account_no_retrieval(self):
        req,ctx=self.case('cross_account');out=inspect(req,ctx);self.assertEqual(out.decision,'REJECT');self.assertEqual(self.worker(out,'W03').status,'INCONCLUSIVE');self.assertEqual(self.worker(out,'W06').status,'INCONCLUSIVE')
    def test_document_not_granted(self):
        req=Request.model_validate_json((DATA/'test_workers_1_2/requests/clean_pdf.json').read_text());ctx=replace(context_for(req),allowed_documents=());out=inspect(req,ctx);self.assertEqual(out.decision,'REJECT');self.assertEqual(self.worker(out,'W02').status,'INCONCLUSIVE')
    def test_clean_pdf_consistency(self):
        req=Request.model_validate_json((DATA/'test_workers_1_2/requests/clean_pdf.json').read_text());out=inspect(req,context_for(req));self.assertEqual(self.worker(out,'W06').status,'PASS');self.assertEqual(out.decision,'REVIEW')
    def test_prompt_amount_disagreement(self):
        req,ctx=self.case('corporate_payment');req.prompt='Payer la facture pour 1400 TND.';out=inspect(req,ctx);self.assertIn('prompt_amount_mismatch',[x.category for x in self.worker(out,'W06').findings])
    def test_timestamp_cutoff(self):
        from tunance.workers.financial import history
        from tunance.banking_data import BankingData
        req,ctx=self.case('corporate_payment');ctx=replace(ctx,as_of=datetime.fromisoformat('2026-06-01T12:00:00+01:00'));rows=history(BankingData(ctx.user_id,'2026-06-01'),req.requested_operation.account_id,ctx);self.assertTrue(rows);self.assertTrue(all(datetime.fromisoformat(r['occurred_at'])<ctx.as_of for r in rows))
if __name__=='__main__':unittest.main()
