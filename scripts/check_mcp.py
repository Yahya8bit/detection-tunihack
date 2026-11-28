import asyncio,json
from tunance.engine import DATA
from tunance.schemas import Request
from scripts.fixture_host import context_for,env_for
from tunance.mcp_client import tool_call
async def main():
    for path in sorted((DATA/'input'/'requests').glob('*.json')):
        req=Request.model_validate_json(path.read_text(encoding='utf8')); result=await tool_call('inspect_request',host_env=env_for(context_for(req)),request=req.model_dump(mode='json'))
        print(path.stem, result if not isinstance(result,dict) else result.get('decision',result))
if __name__=='__main__': asyncio.run(main())
