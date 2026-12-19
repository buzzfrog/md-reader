"""Optional read-only MCP server for explicitly selected Markdown roots."""

import argparse
import sys
from pathlib import Path

from mdreader.files import MARKDOWN_EXTENSIONS, Library, discover, search_library


def create_mcp(libraries: list[Library]):
    """Create an MCP server limited to the supplied libraries."""
    from mcp.server.fastmcp import FastMCP

    if not libraries:
        raise ValueError("At least one library is required.")
    server = FastMCP("mdreader")

    def select(root: int) -> Library:
        if root < 0 or root >= len(libraries):
            raise ValueError("Unknown root.")
        return libraries[root]

    @server.tool()
    def list_roots() -> list[dict[str, str | int]]:
        """List the selected roots and their numeric IDs."""
        return [
            {"id": index, "name": item.root.name or str(item.root)}
            for index, item in enumerate(libraries)
        ]

    @server.tool()
    def list_documents(root: int = 0) -> list[str]:
        """List Markdown files in a selected root."""
        return discover(select(root).root)

    @server.tool()
    def read_document(path: str, root: int = 0) -> str:
        """Read a UTF-8 Markdown file relative to a selected root."""
        return select(root).resolve(path, MARKDOWN_EXTENSIONS).read_text(encoding="utf-8")

    @server.tool()
    def search_documents(query: str, root: int = 0) -> dict[str, object]:
        """Search Markdown lines in a selected root."""
        return search_library(select(root), query)

    return server


def main() -> None:
    """Start the optional MCP server using standard input and output."""
    parser = argparse.ArgumentParser(description="Serve selected Markdown roots over MCP stdio.")
    parser.add_argument("paths", nargs="+", type=Path, help="Markdown files or directories")
    args = parser.parse_args()
    try:
        libraries = [Library.open(path) for path in args.paths]
    except ValueError as exc:
        parser.error(str(exc))
    try:
        server = create_mcp(libraries)
    except ModuleNotFoundError as exc:
        if exc.name != "mcp":
            raise
        print("Install MCP support with: pip install 'mdreader[mcp]'", file=sys.stderr)
        raise SystemExit(1) from exc
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
