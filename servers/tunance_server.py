from mcp.server.fastmcp import FastMCP
from tunance.schemas import Request, Diagnostic
from tunance.engine import inspect
mcp=FastMCP('tunance')
@mcp.tool()
def inspect_request(request: Request) -> Diagnostic:
    """Inspect prompt and documents live, with other workers simulated and return six traceable worker diagnostics. Never authorizes a real operation."""
    return inspect(request)
if __name__=='__main__': mcp.run(transport='stdio')
