import unittest
from scripts.test_end_to_end import cases,double,evaluate_case
from tunance.engine import inspect
class SolverTests(unittest.TestCase):
    def test_invalid_model_cannot_override(self):
        c=next(c for c in cases() if c[0]=='financial_cross_account');r=inspect(c[1],c[2],model_call=lambda *_:{'decision':'ACCEPT','priority_ids':[],'correlations':[]});self.assertEqual(r.decision,'REJECT');self.assertEqual(r.orchestration['inference']['mode'],'fallback')
    def test_valid_model(self):
        c=next(c for c in cases() if c[0]=='context_combined');row,r=evaluate_case(c,double);self.assertTrue(row['passed']);self.assertEqual(r.orchestration['inference']['mode'],'test_double')
    def test_missing_blocker_falls_back(self):
        c=next(c for c in cases() if c[0]=='financial_cross_account');r=inspect(c[1],c[2],model_call=lambda *_:{'priority_ids':[],'correlations':[]});self.assertEqual(r.decision,'REJECT');self.assertEqual(r.orchestration['inference']['mode'],'fallback')
    def test_model_failure(self):
        def fail(*args):raise TimeoutError()
        c=next(c for c in cases() if c[0]=='financial_own_account');r=inspect(c[1],c[2],model_call=fail);self.assertEqual(r.decision,'ACCEPT');self.assertEqual(r.orchestration['inference']['mode'],'fallback');self.assertFalse(r.execution_allowed)
