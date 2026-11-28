"""End-to-end MCP STDIO integration on synthetic fixtures."""
import asyncio,argparse
from scripts.test_end_to_end import cases
from scripts.fixture_host import env_for
from tunance.mcp_client import tool_call
from tunance.schemas import Diagnostic
async def main():
    parser=argparse.ArgumentParser();parser.add_argument("--require-llm",action="store_true");parser.add_argument("--case");args=parser.parse_args()
    total=passed=0
    for name,q,ctx,expected,_,_ in cases():
        if args.case and name!=args.case:continue
        env=env_for(ctx) if ctx else {'TUNANCE_HOST_USER':'','TUNANCE_HOST_SESSION':''}
        out=Diagnostic.model_validate(await tool_call('inspect_request',host_env=env,request=q.model_dump(mode='json')))
        ok=out.decision==expected and len(out.workers)==6 and not out.execution_allowed
        if args.require_llm:ok=ok and out.orchestration.get('inference',{}).get('mode')=='openrouter' and out.report.get('report_status')=='generated'
        total+=1;passed+=ok;print(name,out.decision,out.orchestration.get('inference',{}).get('mode'),'PASS' if ok else 'FAIL')
    print(f'{passed}/{total} passed over MCP');return int(not total or passed!=total)
if __name__=='__main__':raise SystemExit(asyncio.run(main()))
