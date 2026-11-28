import json, unittest, os
from pathlib import Path
from unittest.mock import patch
from tunance.report_generator import generate_report,render_html
from tunance.orchestrator.report_payload import build_payload
from tunance.schemas import Diagnostic
from scripts.test_end_to_end import double

class ReportTests(unittest.TestCase):
    def load(self,name):return Diagnostic.model_validate_json((Path('data/test_end_to_end/results')/(name+'.json')).read_text(encoding='utf8'))
    def test_all_evidence(self):
        paths=[p for p in Path('data/test_end_to_end/results').glob('*.json') if p.name!='summary.json'];self.assertEqual(len(paths),29)
        for p in paths:
            d=Diagnostic.model_validate_json(p.read_text(encoding='utf8'));r=generate_report(d,model_call=double)
            self.assertEqual(r['report_status'],'mock_only');self.assertEqual(r['decision'],d.decision);self.assertFalse(r['execution_allowed']);self.assertEqual(r['customer_response'],d.customer_response)
            originals={f.finding_id:f.model_dump(mode='json') for w in d.workers for f in w.findings};self.assertEqual(set(originals),{f['finding_id'] for f in r['findings']})
            for f in r['findings']:self.assertEqual(f['evidence'],originals[f['finding_id']]['evidence']);self.assertEqual(f['source'],originals[f['finding_id']]['source'])
            for w,s in zip(d.workers,r['worker_sections']):self.assertEqual(w.model_dump(mode='json')['checks'],s['checks'])
    def test_amount_and_units_input(self):
        d=self.load('financial_large_transfer');p,_=build_payload(d.workers,d.decision);f=next(f for w in p['workers'] for f in w['findings'] if f['category']=='amount_anomaly');self.assertEqual(f['observed']['amount_millimes'],4500000);self.assertEqual(f['expected']['max_millimes'],100000)
    def test_velocity_input(self):
        d=self.load('financial_new_device');p,_=build_payload(d.workers,d.decision);f=next(f for w in p['workers'] for f in w['findings'] if f['category']=='request_velocity_anomaly');self.assertEqual(f['observed'],37);self.assertEqual(f['expected'],5);self.assertEqual(f['source']['window_minutes'],10)
    def test_no_raw_payload(self):
        d=self.load('context_combined');p,_=build_payload(d.workers,d.decision);s=json.dumps(p);self.assertNotIn('record_ids',s);self.assertNotIn('ACC-CT-1042',s)
        for w in d.workers[:2]:
            for f in w.findings:self.assertNotIn(f.evidence['observed'],s)
    def test_invalid_report_not_rendered_as_ai(self):
        d=self.load('financial_cross_account');r=generate_report(d,model_call=lambda *_:{'priority_ids':[]});self.assertEqual(r['report_status'],'unavailable');self.assertIsNone(r['executive_summary']);self.assertEqual(r['decision'],'REJECT')
    def test_html_escape(self):
        r=generate_report(self.load('financial_own_account'),model_call=double);r['executive_summary']='<script>alert(1)</script>';h=render_html(r);self.assertNotIn('<script>',h);self.assertIn('&lt;script&gt;',h)
    def test_old_reports_not_reused(self):
        d=self.load('financial_own_account');d.orchestration={'inference':{'mode':'openrouter'},'interpretation':{'priority_ids':[],'correlations':[]}};self.assertEqual(generate_report(d)['report_status'],'unavailable')
    def test_invalid_references(self):
        def bad(meta,decision):
            r=double(meta,decision);r['worker_interpretations'][0]['evidence_ids'].append('fake');return r
        self.assertEqual(generate_report(self.load('financial_own_account'),model_call=bad)['report_status'],'unavailable')
    def test_one_call_and_no_refresh(self):
        d=self.load('financial_own_account');calls=[]
        def model(meta,decision):calls.append(1);return double(meta,decision)
        from tunance.orchestrator.solver import interpret
        d.orchestration=interpret(d.workers,d.decision,model);r=generate_report(d);self.assertEqual(r['report_status'],'mock_only');self.assertEqual(len(calls),1)
    def test_provider_contract_mock_transport(self):
        # No network: emulate the OpenAI-compatible SDK response at the API boundary.
        from types import SimpleNamespace
        import sys
        calls=[]
        def create(**kwargs):
            calls.append(kwargs);p=json.loads(kwargs['messages'][1]['content']);v=double(p['workers'],p['decision'])
            return SimpleNamespace(choices=[SimpleNamespace(finish_reason='stop',message=SimpleNamespace(content=json.dumps(v)))],usage=SimpleNamespace(model_dump=lambda:{'prompt_tokens':100,'completion_tokens':200,'total_tokens':300}))
        sdk=SimpleNamespace(OpenAI=lambda **kw:SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
        with patch.dict(sys.modules,{'openai':sdk}),patch.dict(os.environ,{'TUNANCE_LLM_ENABLED':'true','TUNANCE_ALLOW_EXTERNAL_METADATA':'true','OPENROUTER_API_KEY':'synthetic-test-key','OPENROUTER_MODEL':'test-model'}):
            r=generate_report(self.load('dossier_changed_rib'),refresh=True)
        self.assertEqual(len(calls),1);self.assertEqual(r['report_status'],'generated');self.assertEqual(r['report_inference']['mode'],'openrouter');self.assertEqual(r['report_inference']['usage']['total_tokens'],300);self.assertIn('METRIC DICTIONARY',calls[0]['messages'][0]['content']);self.assertEqual(r['decision'],'REJECT')

    def test_priority_metadata_optional_and_blockers_first(self):
        def response(meta,decision):
            r=double(meta,decision);r.pop('priority_ids');r.pop('correlations')
            for w in r['worker_interpretations']:w.pop('evidence_ids')
            return r
        d=self.load('dossier_changed_rib');r=generate_report(d,model_call=response)
        self.assertEqual(r['report_status'],'mock_only')
        self.assertEqual([f['finding_id'] for f in r['findings'][:len(r['blocking_findings'])]],r['blocking_findings'])
        self.assertEqual(len(r['findings']),sum(len(w.findings) for w in d.workers))
        self.assertEqual(r['decision'],'REJECT')

    def test_reordered_priority_does_not_discard_narrative(self):
        def response(meta,decision):
            r=double(meta,decision);r['priority_ids'].reverse();return r
        r=generate_report(self.load('dossier_changed_rib'),model_call=response)
        self.assertEqual(r['report_status'],'mock_only');self.assertTrue(r['findings'][0]['hard_block'])

    def test_missing_narrative_has_safe_detailed_error(self):
        def response(meta,decision):
            r=double(meta,decision);r['finding_interpretations'].pop();return r
        r=generate_report(self.load('dossier_changed_rib'),model_call=response)
        self.assertEqual(r['report_status'],'unavailable');self.assertIn('FINDING_NARRATIVE_COVERAGE',r['report_inference']['error_detail']);self.assertEqual(r['report_inference']['stage'],'validation');self.assertEqual(r['decision'],'REJECT')

    def test_unknown_citation_still_rejected_with_safe_error(self):
        def response(meta,decision):
            r=double(meta,decision);r['worker_interpretations'][0]['evidence_ids']=['private-untrusted-string'];return r
        r=generate_report(self.load('dossier_changed_rib'),model_call=response)
        self.assertEqual(r['report_status'],'unavailable');self.assertIn('WORKER_EVIDENCE_REFERENCE_MISMATCH',r['report_inference']['error_detail']);self.assertNotIn('private-untrusted-string',r['report_inference']['error_detail'])

    def test_bad_schema_error_does_not_leak_values(self):
        def response(meta,decision):
            r=double(meta,decision);r['executive_summary']={'private':'untrusted-data'};return r
        r=generate_report(self.load('dossier_changed_rib'),model_call=response)
        self.assertEqual(r['report_status'],'unavailable');self.assertIn('executive_summary',r['report_inference']['error_detail']);self.assertNotIn('untrusted-data',r['report_inference']['error_detail'])

    def test_empty_or_omitted_limitations(self):
        d=self.load('dossier_changed_rib')
        for omit in (False,True):
            def response(meta,decision):
                r=double(meta,decision)
                if omit:r.pop('limitations',None)
                else:r['limitations']=[]
                return r
            r=generate_report(d,model_call=response)
            self.assertEqual(r['report_status'],'mock_only')
            self.assertEqual(r['limitations'],[])
            self.assertTrue(r['system_constraints'])
            self.assertEqual(r['decision'],'REJECT')
            self.assertEqual(r['report_inference']['prompt_version'],'report-v2.2')
