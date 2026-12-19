# Markdown Reader CLI Implementation Plan

## Problem

The repository contains only planning documentation (`PROJECT.md`) and Copilot instructions. It has no source code, package manifest, tests, or implementation. Build a standalone Python `mdreader` CLI that serves Markdown from a selected local file or directory on localhost, with secure path handling and a GitHub-inspired browser interface.

## Scope

Implement complete Phase 1 only. Do not implement Phase 2 or Phase 3 features unless explicitly requested later.

## Multi-Step Plan

1. Establish the Python package and development tooling
   - Create `pyproject.toml` for Python 3.14+ using a `src/` layout.
   - Add runtime dependencies: Typer, FastAPI, Uvicorn, markdown-it-py, and Bleach.
   - Add pytest and pytest-related test configuration.
   - Register `mdreader = "mdreader.cli:app"`.
   - Configure package-data inclusion for static CSS and JavaScript resources.
   - Create `src/mdreader/__init__.py`.

2. Implement secure file and path management
   - Build `files.py` to normalize relative and absolute input paths.
   - Resolve the supplied file or directory to an absolute, canonical path.
   - Reject missing paths and unsupported file types.
   - Discover Markdown files recursively for directory input.
   - Define directory README-first and otherwise first-Markdown-file selection.
   - Canonicalize and validate every document/image path against the resolved root.
   - Reject traversal and symlinks that escape the selected root.

3. Implement Markdown rendering
   - Build `renderer.py` with markdown-it-py.
   - Enable practical GitHub-Flavored Markdown features: tables, fenced code blocks, lists, task lists, strikethrough, blockquotes, links, and images.
   - Sanitize rendered HTML with Bleach.
   - Preserve code and link/image semantics needed for the browser interface.
   - Add relative-link and relative-image resolution appropriate to the reader routes.

4. Implement the local HTTP application
   - Build `server.py` as a FastAPI application.
   - Add routes for the reader interface, document content, file metadata/navigation, and static assets.
   - Serve only Markdown and permitted relative resources from the selected root.
   - Bind Uvicorn to `127.0.0.1` and keep external network exposure disabled.
   - Add clear handling for occupied ports and invalid server startup.
   - Avoid executing or interpreting document content as code.

5. Build the browser interface
   - Create static CSS and JavaScript resources.
   - Implement a responsive GitHub-inspired layout with sidebar and main content.
   - Navigate Markdown documents without leaving the reader.
   - Convert relative Markdown links to reader routes.
   - Resolve relative image references through the server.
   - Support light and dark themes and basic code block/table styling.

6. Implement the Typer CLI
   - Build `cli.py` with a default Markdown-file or directory command.
   - Support `--port` with default `8765`.
   - Support `--no-browser`.
   - Show clear errors for missing paths, invalid paths, unavailable ports, and server startup failures.
   - Open the default browser automatically unless disabled.
   - Use the FastAPI/Uvicorn server in a way that keeps the CLI independently usable from target repositories.

7. Add focused automated tests
   - Test CLI parsing and default/custom options.
   - Test relative and absolute file/directory discovery.
   - Test README-first and fallback document selection.
   - Test Markdown rendering, tables, code blocks, task lists, links, and images.
   - Test missing files and invalid paths.
   - Test traversal and symlink escape prevention.
   - Test HTTP routes and static resource delivery.
   - Test localhost binding and root isolation.

8. Create documentation
   - Add `README.md` with installation, editable installation, uv installation, usage, browser behavior, security model, development commands, and test commands.
   - Include a single-test pytest example.
   - Document remaining Phase 1 limitations, if any.

9. Install, run, and verify end to end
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
