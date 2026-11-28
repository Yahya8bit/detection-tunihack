import sys, os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from tunance.engine import ROOT
async def tool_call(name, *, host_env=None, **kwargs):
    params=StdioServerParameters(command=sys.executable,args=['-m','servers.tunance_server'],cwd=str(ROOT),env={**os.environ,'PYTHONPATH':str(ROOT),**(host_env or {})})
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            result=await session.call_tool(name,kwargs)
            if result.isError: raise RuntimeError(str(result.content))
            return result.structuredContent or result.content
