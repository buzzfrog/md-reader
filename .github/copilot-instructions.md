# Copilot Instructions

## Repository state

This repository is in the planning phase for a standalone Python CLI. `PROJECT.md` is the authoritative product and implementation specification. No implementation source files, package manifest, or build configuration exist yet.

Before implementation work, read `PROJECT.md`. Implement only Phase 1 unless the user explicitly expands scope. Do not add Phase 2 or Phase 3 features.

## Build, test, and lint

No build, test, or lint commands exist in the current checkout.

- Confirm the checkout state with `git status --short --branch`.
- When implementation begins, create and use a `pyproject.toml` with Python 3.14+, Typer, FastAPI, Uvicorn, markdown-it-py, Bleach, and pytest.
- Use `pytest` for the test suite. Document the canonical full-suite command and single-test command in the README once the project is populated.
- Run `pip install -e .` for editable installation and verify `mdreader --help` from the repository environment.
- Prefer the repository's existing package manager and task runner; do not add or substitute tooling without evidence.

## Architecture

The planned implementation uses a `src/` package layout:

- `src/mdreader/cli.py` owns Typer commands and startup.
- `src/mdreader/server.py` owns the FastAPI application and HTTP routes.
- `src/mdreader/renderer.py` owns Markdown parsing and sanitization.
- `src/mdreader/files.py` owns discovery, navigation, path resolution, and security boundaries.
- `src/mdreader/static/` owns the browser HTML resources, CSS, and JavaScript.

Keep these components loosely coupled and testable. The server must expose only content under the selected root, bind to `127.0.0.1`, and never expose arbitrary filesystem paths.

## Conventions

Use clean, maintainable Python code with type hints. Follow existing patterns once implementation files are added.

CLI behavior must accept relative and absolute paths and default to port `8765`. Phase 1 is complete only when the acceptance criteria in `PROJECT.md` are verified.

## Security and validation

- Do not invent credentials, secrets, endpoints, permissions, or security requirements.
- Preserve any existing authentication, authorization, input-validation, and secret-management patterns.
- Reject traversal and symlink escapes outside the selected root.
- Sanitize Markdown-generated HTML and do not execute document content.
- When security-sensitive behavior is changed, identify the relevant tests and verify them with the repository's established commands.

## Documentation

- Keep README and other project documentation in sync when behavior or commands change.
- Document public behavior and configuration in the repository's existing documentation locations.
