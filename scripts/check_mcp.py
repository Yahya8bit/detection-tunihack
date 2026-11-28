import asyncio,json
from tunance.engine import DATA
from tunance.mcp_client import tool_call
async def main():
    for path in sorted((DATA/'input'/'requests').glob('*.json')):
        result=await tool_call('inspect_request',request=json.loads(path.read_text(encoding='utf8')))
        print(path.stem, result if not isinstance(result,dict) else result.get('decision',result))
if __name__=='__main__': asyncio.run(main())
