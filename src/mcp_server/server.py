from mcp.server.fastmcp import FastMCP

from mcp_server.services import (
    add_numbers,
    get_user_by_id,
)

mcp = FastMCP("Test MCP Server")


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return add_numbers(a, b)


@mcp.tool()
def get_user(user_id: int) -> dict:
    """Get user by ID."""
    return get_user_by_id(user_id)


# ASGI application for Streamable HTTP
app = mcp.streamable_http_app()


if __name__ == "__main__":
    mcp.run(transport="streamable-http")