---
title: Markdown Reader
description: Install and use the local Markdown reader CLI.
---

Read Markdown files in a browser without modifying the repository being read.
Python 3.14 or later is required.

## Installation

From the project directory, install the CLI with uv:

```bash
uv tool install .
```

After changing the source, run `uv tool install --force .` again, then restart
any running `mdreader` process and reload the browser tab.

For development, create a virtual environment and install the project:

```bash
uv venv --python 3.14
source .venv/bin/activate
pip install -e '.[test]'
```

## Usage

```bash
mdreader README.md
mdreader docs/
mdreader .
mdreader ~/project-a ~/project-b
mdreader . --port 9000
mdreader . --no-browser
mdreader . --verbose
mdreader --help
```

The server binds to `127.0.0.1`, defaults to port `8765`, and opens your
default browser unless `--no-browser` is set. Stop it with Ctrl+C. A directory
opens its root `README.md` when available, otherwise the first Markdown file.
For a file, its parent directory is the browsing root. Select files in the
left pane or follow relative Markdown links. The right pane's outline links to
the current document's headings. Use the labeled arrow tabs at the edges of
the reader or panes to show or hide them. On desktop, the file pane starts
open and the outline starts closed; on narrow screens both start closed and
only one can be open at a time. Pane
visibility is remembered separately for desktop and narrow screens in browser
storage for the current server origin, including its port. Provide multiple
paths to select between repositories using the file pane. Each path is a
separate root, and search, links, and images stay within the selected root.
Files and the current document refresh every two seconds while the tab is visible.
Server startup and HTTP access logs are hidden by default. Use `--verbose` to
display them.

The startup message includes the local URL; open it manually if the browser
does not launch. Some desktop launchers cannot reliably report launch failures.

The file pane search filters Markdown filenames, ignoring case, as you type. It
does not search document contents or directory names. The file list updates as
files change. Markdown files inside dot-prefixed directories and `node_modules`
directories are omitted from the file list.

Use the reading controls above a document to adjust text size and width, or
collapse and expand sections from their headings or with the all-sections
buttons. Selecting a heading from the page outline expands its section as
needed. The page outline is available in the right pane for quick navigation.
The theme button saves your light or dark preference in browser storage for
the current server origin, including its port.

GitHub-style `NOTE`, `TIP`, `IMPORTANT`, `WARNING`, and `CAUTION` alerts
are displayed as callouts. Mermaid fenced code blocks render locally in an
isolated browser frame. Invalid diagrams show the original source and an error.
The bundled Mermaid version is 11.17.2 and its license is distributed with it.

## Optional MCP server

Install the extra to expose read-only Markdown tools over MCP standard I/O:

```bash
pip install -e '.[mcp]'
mdreader-mcp /path/to/project-a /path/to/project-b
```

Configure an MCP client to launch `mdreader-mcp` with the paths as arguments.
The `list_roots`, `list_documents`, `read_document`, and `search_documents`
tools use zero-based root IDs. Only the selected roots are accessible, and the
server does not start an HTTP listener. Grant access only to trusted MCP clients.

## Security and limitations

The reader serves Markdown and supported raster images inside the selected
root. Traversal and symlinks resolving outside that root are rejected. Raw
HTML is disabled and generated HTML is sanitized. Documents cannot execute
scripts through the reader. External links and images may contact their
respective sites when opened or loaded. Do not expose the local server through
a network proxy. As with other local file viewers, avoid changing the selected
directory concurrently with requests from untrusted sources.
Mermaid runs in a sandboxed frame with network connections disabled; interactive
diagram links and callbacks are not supported.

Only Markdown links are navigated inside the reader; other relative file
links and SVG images are not served. Markdown files must be UTF-8 encoded.
The MCP `search_documents` tool searches literal text within individual
source lines, not across lines. Refresh scans files on demand, so large
directories may be slow.

## Development

Run all tests or one test:

```bash
pip install -e '.[test,mcp]'
pytest
pytest tests/test_reader.py::test_confinement
```
