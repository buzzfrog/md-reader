# Project: Markdown Reader CLI (mdreader)

## Objective

Create a standalone Python CLI application called `mdreader`.

The application allows developers to browse and read Markdown
files from any local Git repository in a web browser.

The tool must be maintained in a separate GitHub repository
and must not require modifications to the repositories
containing the Markdown files.

## Architecture

Use a modular Python architecture:

personal-devtools/
├── pyproject.toml
├── README.md
├── src/
│   └── mdreader/
│       ├── __init__.py
│       ├── cli.py
│       ├── server.py
│       ├── renderer.py
│       ├── files.py
│       └── static/
│           ├── style.css
│           └── app.js
└── tests/

Responsibilities:

- cli.py: CLI argument parsing and application startup.
- server.py: Local HTTP server and routes.
- renderer.py: Markdown-to-HTML rendering.
- files.py: File discovery, navigation, and path validation.
- static/: Browser interface, styling, and JavaScript.

Keep components loosely coupled and testable.

## Technology Stack

- Python 3.14+
- Typer for CLI commands
- FastAPI for the local HTTP server
- Uvicorn for serving the application
- markdown-it-py for Markdown rendering
- Bleach for HTML sanitization
- Python webbrowser for opening the default browser
- pytest for automated testing
- pyproject.toml for packaging

## CLI Requirements

Support the following commands:

1. Open a Markdown file:

   mdreader README.md

2. Browse a documentation directory:

   mdreader docs/

3. Browse the current repository:

   mdreader .

4. Specify a custom port:

   mdreader . --port 9000

5. Disable automatic browser opening:

   mdreader . --no-browser

6. Enable server startup and access logs:

   mdreader . --verbose

7. Display help:

   mdreader --help

The CLI should accept both relative and absolute paths.

Default port: 8765.

If the port is unavailable, display a clear error message.

## Application Behavior

When executed:

1. Validate the supplied path.
2. Resolve the absolute filesystem path.
3. Discover Markdown files within the selected directory.
4. Start a local HTTP server.
5. Automatically open the browser unless disabled.
6. Display the Markdown reader interface.

Bind the server to 127.0.0.1 by default.

Do not expose the server to external networks.

## Browser Interface

Implement a GitHub-inspired Markdown reader.

The interface should include:

- Sidebar displaying available Markdown files.
- Main content area displaying rendered Markdown.
- Navigation between Markdown documents.
- Syntax highlighting for code blocks.
- Support for Markdown tables.
- Support for relative links between Markdown files.
- Responsive layout.
- Light and dark themes.
- GitHub-like typography and styling.

When opening a directory, display README.md by default
if it exists.

Otherwise, display the first available Markdown file.

When opening a single Markdown file, show that file directly.

## Markdown Rendering

Support GitHub Flavored Markdown where practical:

- Headings
- Lists
- Tables
- Fenced code blocks
- Blockquotes
- Links
- Images
- Task lists
- Strikethrough

Use markdown-it-py with appropriate plugins.

Sanitize generated HTML before displaying it.

Ensure relative Markdown links navigate within the reader.

Ensure relative image references work correctly.

## Security Requirements

- Serve only files within the selected root directory.
- Prevent directory traversal attacks.
- Reject paths escaping the root through symlinks.
- Do not execute code contained in Markdown documents.
- Sanitize rendered HTML.
- Bind exclusively to localhost by default.
- Do not allow arbitrary filesystem access.

## Packaging

Create a valid pyproject.toml.

Register the CLI entry point:

```toml
[project.scripts]
mdreader = "mdreader.cli:app"
```

Use a src-based Python package layout.

Ensure package resources such as CSS and JavaScript
are included in the distribution.

The application must support editable installation:

```bash
pip install -e .
```

Also support installation using uv:

```bash
uv tool install .
```

After installation, the following command must work
from any directory:

```bash
mdreader .
```

## Testing

Use pytest.

Implement tests covering:

- CLI argument parsing.
- File and directory discovery.
- Markdown rendering.
- Relative link resolution.
- Missing files.
- Invalid paths.
- Directory traversal prevention.
- Symlink escape prevention.
- HTTP endpoints.

## Implementation Priorities

### Phase 1: Minimum Viable Product

- Functional Python CLI.
- Local FastAPI server.
- Markdown rendering.
- File navigation.
- GitHub-like styling.
- Relative links.
- Basic security.
- Automated tests.

### Phase 2: Developer Experience

- Automatic refresh when Markdown files change.
- Table of contents.
- Full-text search.
- Improved syntax highlighting.
- Persistent dark mode preference.

### Phase 3: Advanced Features

- Mermaid diagram rendering.
- GitHub-style admonitions.
- Multiple repository support.
- Optional MCP integration.

Do not implement Phase 2 or Phase 3 until Phase 1
is complete and tested.

## Acceptance Criteria

The implementation is complete when:

1. The project installs successfully as a Python CLI.
2. `mdreader README.md` opens the rendered document.
3. `mdreader .` displays a navigable Markdown file browser.
4. Relative Markdown links and images work correctly.
5. Markdown tables and code blocks render correctly.
6. The server runs locally without external exposure.
7. Files outside the selected root cannot be accessed.
8. The CLI works independently of the target repository.
9. Automated tests pass.
10. README.md documents installation, usage, and development.

## Instructions to the Coding Agent

Implement the complete Phase 1 application.

Create all necessary source files, configuration,
tests, and documentation.

Use clean, maintainable Python code with type hints.

Prefer simple solutions over unnecessary abstractions.

Do not modify the target Git repository.

Run the automated tests and resolve any failures.

Verify that the CLI can be installed and launched.

Document any remaining limitations in README.md.
