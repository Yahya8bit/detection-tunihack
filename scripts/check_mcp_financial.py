"""End-to-end STDIO smoke test with isolated fixture host contexts."""
import asyncio,json
from tunance.mcp_client import tool_call
from scripts.test_workers_3_4_5_6 import BASE,make_request,matches
from scripts.fixture_host import context_for,env_for
from tunance.schemas import Diagnostic
async def main():
    passed=0;paths=sorted((BASE/'requests').glob('*.json'))
    for p in paths:
        c=json.loads(p.read_text());req=make_request(c);raw=await tool_call('inspect_request',host_env=env_for(context_for(req,c)),request=req.model_dump(mode='json'));out=Diagnostic.model_validate(raw);ok=matches(out,json.loads((BASE/'expected'/p.name).read_text()));passed+=ok;print(p.stem,out.decision,'PASS' if ok else 'FAIL')
    print(f'{passed}/{len(paths)} passed over MCP');return 0 if passed==len(paths) else 1
if __name__=='__main__':raise SystemExit(asyncio.run(main()))
