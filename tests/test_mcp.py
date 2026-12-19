"""MCP stdio integration tests."""

import asyncio
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_mcp_stdio_confines_reads_and_search(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "README.md").write_text("first-only", encoding="utf-8")
    (second / "README.md").write_text("second-only", encoding="utf-8")
    (first / "escape.md").symlink_to(second / "README.md")

    async def exercise() -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mdreader.mcp_server", str(first), str(second)],
        )
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert {tool.name for tool in tools.tools} == {
                "list_roots", "list_documents", "read_document", "search_documents"
            }
            result = await session.call_tool("read_document", {"root": 1, "path": "README.md"})
            assert not result.isError and result.content[0].text == "second-only"
            for path in ("../second/README.md", "escape.md"):
                result = await session.call_tool("read_document", {"root": 0, "path": path})
                assert result.isError
            result = await session.call_tool("read_document", {"root": -1, "path": "README.md"})
            assert result.isError
            result = await session.call_tool("search_documents", {"root": 0, "query": "second-only"})
            assert not result.isError and result.structuredContent == {"results": [], "errors": []}

    asyncio.run(exercise())
