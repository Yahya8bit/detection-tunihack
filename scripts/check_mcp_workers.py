import asyncio,json
from tunance.engine import DATA
from tunance.mcp_client import tool_call
async def main():
    for p in sorted((DATA/'test_workers_1_2/requests').glob('*.json')):
        result=await tool_call('inspect_request',request=json.loads(p.read_text(encoding='utf8')))
        print(p.stem,result.get('decision') if isinstance(result,dict) else result)
if __name__=='__main__': asyncio.run(main())
