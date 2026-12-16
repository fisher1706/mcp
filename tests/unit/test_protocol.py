"""Protocol-level tests: talk to the FastMCP server over an in-memory MCP session."""

import json
from collections.abc import AsyncIterator

import pytest
from mcp import ClientSession
from mcp.shared.memory import create_connected_server_and_client_session

from mcp_server.server import mcp

pytestmark = pytest.mark.anyio


@pytest.fixture
async def client() -> AsyncIterator[ClientSession]:
    # The helper performs the MCP initialize handshake before yielding.
    async with create_connected_server_and_client_session(mcp) as session:
        yield session


async def test_server_connection(client: ClientSession):
    assert client.get_server_capabilities() is not None
    await client.send_ping()


async def test_tools_list(client: ClientSession):
    result = await client.list_tools()

    names = {tool.name for tool in result.tools}

    assert {"add", "get_user"} <= names


async def test_add_tool(client: ClientSession):
    result = await client.call_tool("add", {"a": 10, "b": 20})

    assert not result.isError
    assert result.structuredContent == {"result": 30}


async def test_get_user_tool(client: ClientSession):
    result = await client.call_tool("get_user", {"user_id": 1})

    assert not result.isError
    # A bare `dict` return annotation yields no structured output, only JSON text content.
    assert json.loads(result.content[0].text) == {"id": 1, "name": "Alice"}


async def test_get_missing_user_tool(client: ClientSession):
    result = await client.call_tool("get_user", {"user_id": 999})

    assert result.isError
    assert "User not found" in result.content[0].text


async def test_invalid_tool_arguments(client: ClientSession):
    result = await client.call_tool("add", {"a": 10})

    assert result.isError


async def test_unknown_tool(client: ClientSession):
    result = await client.call_tool("does_not_exist", {})

    assert result.isError
