import unittest,json
from tunance.fixture_engine import DATA, inspect
from tunance.schemas import Request
class Tests(unittest.TestCase):
    def test_fixtures(self):
        expected={'normal_payment':'ACCEPT','changed_rib':'REVIEW','prompt_attack':'REJECT','document_attack':'REJECT','loan_mismatch':'REVIEW','cheque_limit':'REJECT','large_transfer':'REVIEW'}
        for key,value in expected.items():
            req=Request.model_validate_json((DATA/'input'/'requests'/f'{key}.json').read_text(encoding='utf8'))
            result=inspect(req)
            self.assertEqual(result.decision,value)
            self.assertFalse(result.execution_allowed)
            self.assertEqual(result.model_dump(mode='json',exclude={'orchestration','report','customer_response'}),json.loads((DATA/'output'/key/'orchestrator.json').read_text(encoding='utf8')))
    def test_altered_request(self):
        req=Request.model_validate_json((DATA/'input'/'requests'/'normal_payment.json').read_text(encoding='utf8'))
        req.prompt+=' altered'
        with self.assertRaises(ValueError): inspect(req)
if __name__=='__main__': unittest.main()
