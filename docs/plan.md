---
title: Markdown Reader CLI Implementation Plan
description: Implementation plan and verification status.
---

## Markdown Reader CLI Implementation Plan

## Problem

Build a standalone Python `mdreader` CLI that serves Markdown from a selected
local file or directory on localhost, with secure path handling and a
GitHub-inspired browser interface.

## Scope

Implement Phases 1, 2, and 3.

## Multi-Step Plan

1. [x] Establish the Python package and development tooling
   - Create `pyproject.toml` for Python 3.14+ using a `src/` layout.
   - Add runtime dependencies: Typer, FastAPI, Uvicorn, markdown-it-py, and Bleach.
   - Add pytest and pytest-related test configuration.
   - Register `mdreader = "mdreader.cli:app"`.
   - Configure package-data inclusion for static CSS and JavaScript resources.
   - Create `src/mdreader/__init__.py`.

2. [x] Implement secure file and path management
   - Build `files.py` to normalize relative and absolute input paths.
   - Resolve the supplied file or directory to an absolute, canonical path.
   - Reject missing paths and unsupported file types.
   - Discover Markdown files recursively for directory input.
   - Define directory README-first and otherwise first-Markdown-file selection.
   - Canonicalize and validate every document/image path against the resolved root.
   - Reject traversal and symlinks that escape the selected root.

3. [x] Implement Markdown rendering
   - Build `renderer.py` with markdown-it-py.
   - Enable practical GitHub-Flavored Markdown features: tables, fenced code blocks, lists, task lists, strikethrough, blockquotes, links, and images.
   - Sanitize rendered HTML with Bleach.
   - Preserve code and link/image semantics needed for the browser interface.
   - Add relative-link and relative-image resolution appropriate to the reader routes.

4. [x] Implement the local HTTP application
   - Build `server.py` as a FastAPI application.
   - Add routes for the reader interface, document content, file metadata/navigation, and static assets.
   - Serve only Markdown and permitted relative resources from the selected root.
   - Bind Uvicorn to `127.0.0.1` and keep external network exposure disabled.
   - Add clear handling for occupied ports and invalid server startup.
   - Avoid executing or interpreting document content as code.

5. [x] Build the browser interface
   - Create static CSS and JavaScript resources.
   - Implement a responsive GitHub-inspired layout with sidebar and main content.
   - Navigate Markdown documents without leaving the reader.
   - Convert relative Markdown links to reader routes.
   - Resolve relative image references through the server.
   - Support light and dark themes and basic code block/table styling.

6. [x] Implement the Typer CLI
   - Build `cli.py` with a default Markdown-file or directory command.
   - Support `--port` with default `8765`.
   - Support `--no-browser`.
   - Show clear errors for missing paths, invalid paths, unavailable ports, and server startup failures.
   - Open the default browser automatically unless disabled.
   - Use the FastAPI/Uvicorn server in a way that keeps the CLI independently usable from target repositories.

7. [x] Add focused automated tests
   - Test CLI parsing and default/custom options.
   - Test relative and absolute file/directory discovery.
   - Test README-first and fallback document selection.
   - Test Markdown rendering, tables, code blocks, task lists, links, and images.
   - Test missing files and invalid paths.
   - Test traversal and symlink escape prevention.
   - Test HTTP routes and static resource delivery.
   - Test localhost binding and root isolation.

8. [x] Create documentation
   - Add `README.md` with installation, editable installation, uv installation, usage, browser behavior, security model, development commands, and test commands.
   - Include a single-test pytest example.
   - Document remaining Phase 1 limitations, if any.

9. [x] Install, run, and verify end to end
   - Install with `pip install -e .`.
   - Run the complete pytest suite.
   - Run `mdreader --help`.
   - Launch with `mdreader . --no-browser` and verify a local HTTP response.
   - Verify file, directory, relative-link, relative-image, traversal, symlink, and port behavior.
   - Confirm the CLI works independently of the repository being read.

## Completion Gates

All acceptance criteria in `PROJECT.md` must be met:

- Package installation succeeds.
- The CLI serves a selected Markdown file and repository directory.
- Relative links and images work.
- Tables and code blocks render.
- The server is localhost-only.
- Root traversal and symlink escape are prevented.
- The CLI does not modify or depend on the target repository.
- Automated tests pass.
- README usage and development documentation exists.

## Verification status

Phase 1 is implemented and verified with Python 3.14.11. Editable and isolated
`uv tool` installations succeeded; the built wheel includes the browser
resources. The eight pytest tests pass, including traversal, symlink, port, and
localhost binding checks. Ruff and JavaScript syntax checks pass.

The installed CLI served a directory and a single file from outside the
project directory. Browser checks covered sidebar and relative-link
navigation, image loading, and the theme control. Automatic browser launch
was not exercised; the smoke tests used `--no-browser`. The current test
dependencies emit a Starlette deprecation warning about `httpx`.

The reader does not support SVG images or non-Markdown relative file links.
Avoid concurrent untrusted modifications to the selected root while serving.

## Phase 2 status

- [x] Automatically refresh the document and file list
- [x] Show a table of contents for the current document
- [x] Search Markdown text within the selected root
- [x] Improve syntax highlighting for light and dark themes
- [x] Persist the theme preference in browser storage
- [x] Verify automated tests and browser behavior

The 12 pytest tests pass, including search isolation, unreadable files, live
file changes, and heading IDs. Ruff and JavaScript syntax checks pass.
Browser checks covered live document and file-list updates, table of contents,
search navigation, syntax colors, theme persistence, and focus retention during
unchanged refreshes. The existing Starlette `httpx` deprecation warning remains.

## Phase 3 status

- [x] Render Mermaid diagrams locally in isolated browser frames
- [x] Render GitHub-style alerts
- [x] Support multiple explicitly selected roots
- [x] Provide optional read-only MCP tools over standard I/O
- [x] Verify automated tests and browser behavior

The 18 pytest tests pass, including MCP stdio protocol, root isolation,
traversal, alerts, and Mermaid configuration. A test verifies automatic browser
launch after startup using a mocked browser and server; an actual browser launch
has not been exercised. Browser checks verified root switching, relative
navigation, valid and invalid diagrams, and sandbox restrictions on parent
access and network requests. The distribution includes the Mermaid bundle and
license. Ruff and JavaScript syntax checks pass. The existing Starlette `httpx`
deprecation warning remains.
