import asyncio,json
from tunance.engine import DATA
from tunance.schemas import Request
from tunance.mcp_client import tool_call
from scripts.fixture_host import context_for,env_for
async def main():
    for p in sorted((DATA/'test_workers_1_2/requests').glob('*.json')):
        req=Request.model_validate_json(p.read_text(encoding='utf8'))
        result=await tool_call('inspect_request',host_env=env_for(context_for(req)),request=req.model_dump(mode='json'))
        print(p.stem,result.get('decision') if isinstance(result,dict) else result)
if __name__=='__main__': asyncio.run(main())
