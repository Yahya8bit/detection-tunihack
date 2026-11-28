"""Explicit opt-in: upload ONLY synthetic case IDs, labels and sanitized metrics, never raw graph state."""
import argparse,os
from datetime import datetime,timezone
from scripts.test_end_to_end import cases,evaluate_case

def main():
    from dotenv import load_dotenv
    load_dotenv()
    parser=argparse.ArgumentParser();parser.add_argument('--upload-synthetic-metrics',action='store_true',required=True);args=parser.parse_args()
    from langsmith import Client
    from langsmith.evaluation import evaluate
    from langsmith import traceable,tracing_context
    from langsmith.run_helpers import trace
    registry={c[0]:c for c in cases()};client=Client();name='Tunance-E2E-'+datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f');ds=client.create_dataset(dataset_name=name,description='Synthetic case IDs and expected security decisions only')
    client.create_examples(dataset_id=ds.id,inputs=[{'case_id':k} for k in registry],outputs=[{'decision':v[3]} for v in registry.values()])
    @traceable(name='Tunance-evaluation',run_type='chain')
    def target(inputs):
        row,out=evaluate_case(registry[inputs['case_id']]);
        for w in out.workers:
            with trace(name=w.worker_id,run_type='chain',inputs={'worker':w.worker_id}) as span:
                span.end(outputs={'status':w.status,'finding_count':len(w.findings),'metrics':[c for c in w.checks if c.get('type')=='execution_metrics']})
        return {'decision':row['actual'],'metrics':row['metrics'],'report_status':row['report_status'],'solver_mode':row['solver']['mode'],'latency_ms':row['elapsed_ms'],'usage':row['solver']['usage']}
    def decision_accuracy(outputs,reference_outputs):return {'key':'decision_accuracy','score':int(outputs['decision']==reference_outputs['decision'])}
    def evidence_coverage(outputs):return {'key':'evidence_coverage','score':int(outputs['metrics']['evidence_coverage'])}
    def policy_enforcement(outputs):return {'key':'policy_enforcement','score':int(outputs['metrics']['policy_enforced'])}
    def llm_success(outputs):return {'key':'llm_success','score':int(outputs['solver_mode']=='openrouter' and outputs['report_status']=='generated')}
    with tracing_context(enabled=True):evaluate(target,data=name,evaluators=[decision_accuracy,evidence_coverage,policy_enforcement,llm_success],experiment_prefix='tunance-e2e',max_concurrency=1)
if __name__=='__main__':main()
