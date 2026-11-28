try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from mcp.server.fastmcp import FastMCP
from tunance.schemas import Request, Diagnostic
from tunance.engine import inspect
from tunance.trusted_context import from_environment
mcp=FastMCP('tunance')
@mcp.tool()
def inspect_request(request: Request) -> Diagnostic:
    """Inspect all six workers live and return six traceable worker diagnostics. Never authorizes a real operation."""
    return inspect(request, from_environment())
if __name__=='__main__': mcp.run(transport='stdio')
