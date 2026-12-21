"""Tests for the local Markdown reader."""

import http.client
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import typer
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from mdreader.cli import app, launch_browser
from mdreader.files import IMAGE_EXTENSIONS, MARKDOWN_EXTENSIONS, Library, discover
from mdreader.renderer import render
from mdreader.server import create_app


@pytest.fixture
def library(tmp_path: Path) -> Library:
    (tmp_path / "README.md").write_text("# Home", encoding="utf-8")
    (tmp_path / "guide").mkdir()
    (tmp_path / "guide" / "intro.md").write_text(
        "# Intro\n\n[Home](../README.md#home)\n\n![Picture](image.png)", encoding="utf-8"
    )
    (tmp_path / "guide" / "image.png").write_bytes(b"image")
    return Library.open(tmp_path)


def test_discovery_and_selection(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(library.root)
    assert Library.open(Path(".")).initial == "README.md"
    assert Library.open(Path("guide/intro.md")).initial == "intro.md"
    assert Library.open(library.root / "guide").initial == "intro.md"
    assert discover(library.root) == ["guide/intro.md", "README.md"]


def test_discovery_excludes_node_modules_and_dot_folders(library: Library) -> None:
    (library.root / "node_modules").mkdir()
    (library.root / "node_modules" / "package.md").write_text("# Package", encoding="utf-8")
    (library.root / ".hidden").mkdir()
    (library.root / ".hidden" / "secret.md").write_text("# Secret", encoding="utf-8")
    (library.root / "guide" / ".cache").mkdir()
    (library.root / "guide" / ".cache" / "cached.md").write_text("# Cached", encoding="utf-8")

    assert discover(library.root) == ["guide/intro.md", "README.md"]
    with pytest.raises(ValueError):
        library.resolve("node_modules/package.md", MARKDOWN_EXTENSIONS)
    with pytest.raises(ValueError):
        library.resolve(".hidden/secret.md", MARKDOWN_EXTENSIONS)


def test_invalid_sources(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Cannot access"):
        Library.open(tmp_path / "missing")
    with pytest.raises(ValueError, match="No Markdown"):
        Library.open(tmp_path)
    file = tmp_path / "file.txt"
    file.touch()
    with pytest.raises(ValueError, match="must be Markdown"):
        Library.open(file)


def test_confinement(library: Library, tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside.md"
    outside.write_text("secret", encoding="utf-8")
    (tmp_path / "escape.md").symlink_to(outside)
    (tmp_path / "escapedir").symlink_to(tmp_path.parent, target_is_directory=True)
    assert "escape.md" not in discover(tmp_path)
    for path in ["../secret.md", "/etc/passwd", "escape.md", "escapedir/secret.md", "guide\\intro.md"]:
        with pytest.raises(ValueError):
            library.resolve(path, MARKDOWN_EXTENSIONS)
    with pytest.raises(ValueError):
        library.resolve("README.md", IMAGE_EXTENSIONS)


def test_render_gfm_and_sanitization() -> None:
    result = render(
        "# Heading\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n"
        "- [x] Done\n\n~~old~~\n\n```python\nprint('hi')\n```\n\n"
        "<script>alert(1)</script>\n\n[bad](javascript:alert(1))",
        "README.md",
    )
    assert '<h1 id="heading">' in result
    assert "<table>" in result
    assert 'type="checkbox"' in result and "checked" in result and "disabled" in result
    assert "<s>old</s>" in result
    assert '<code class="language-python">' in result and '<span class=' in result
    assert "<script>" not in result and 'href="javascript:' not in result


def test_relative_links_and_images() -> None:
    result = render(
        "[home](../README.md#home) ![alt](images/a%20b.png) [escape](../../secret.md) "
        "[web](https://example.com) [anchor](#heading)",
        "guide/intro.md",
    )
    assert 'href="/?file=README.md#home"' in result
    assert 'src="/api/image?path=guide%2Fimages%2Fa+b.png"' in result
    assert 'href=""' in result
    assert 'href="https://example.com"' in result
    assert 'href="#heading"' in result


def test_heading_ids_are_unique_and_use_visible_text() -> None:
    html = render("# **Hello** `world`\n\n## Hello world\n\n## Hello world-1\n\n# !!!", "a.md")
    assert 'id="hello-world"' in html
    assert 'id="hello-world-1"' in html
    assert 'id="hello-world-1-1"' in html
    assert 'id="section"' in html


def test_search_confines_paths_and_reports_unreadable_files(library: Library, tmp_path: Path) -> None:
    (tmp_path / "guide" / "intro.md").write_text("Alpha\nsecond ALPHA\n", encoding="utf-8")
    (tmp_path / "invalid.md").write_bytes(b"\xff")
    outside = tmp_path.parent / f"{tmp_path.name}-outside-search.md"
    outside.write_text("alpha secret", encoding="utf-8")
    (tmp_path / "external.md").symlink_to(outside)
    client = TestClient(create_app(library))
    result = client.get("/api/search", params={"q": "alpha"}).json()
    assert result["results"] == [
        {"path": "guide/intro.md", "line": 1, "text": "Alpha"},
        {"path": "guide/intro.md", "line": 2, "text": "second ALPHA"},
    ]
    assert result["errors"] == ["invalid.md"]
    assert client.get("/api/search", params={"q": "  "}).status_code == 400
    assert client.get("/api/search", params={"q": "no match"}).json()["results"] == []


def test_changes_are_visible_to_document_files_and_search(library: Library) -> None:
    client = TestClient(create_app(library))
    file = library.root / "README.md"
    assert "Home" in client.get("/api/document", params={"path": "README.md"}).json()["html"]
    file.write_text("# Updated\nfresh words", encoding="utf-8")
    (library.root / "new.md").write_text("fresh words", encoding="utf-8")
    assert "Updated" in client.get("/api/document", params={"path": "README.md"}).json()["html"]
    assert "new.md" in client.get("/api/files").json()["files"]
    assert len(client.get("/api/search", params={"q": "fresh words"}).json()["results"]) == 2
    file.unlink()
    assert client.get("/api/document", params={"path": "README.md"}).status_code == 404


def test_complete_highlight_styles_are_available(library: Library) -> None:
    client = TestClient(create_app(library))
    css = client.get("/api/highlight.css")
    assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
    assert ".syntax pre .mi" in css.text
    assert "body.dark .syntax pre .mi" in css.text
    html = render("```python\nnumber = 123\n```\n\n```not-a-language\n<safe>\n```", "a.md")
    assert '<span class="mi">123</span>' in html
    assert "&lt;safe&gt;" in html


def test_github_alerts_preserve_content_and_regular_quotes() -> None:
    html = render(
        "> [!WARNING]\n> **Caution** and [link](guide.md)\n\n"
        "> ordinary quote\n\n> [!UNKNOWN]\n> text",
        "README.md",
    )
    assert 'class="markdown-alert markdown-alert-warning"' in html
    assert "<strong>Warning</strong>" in html and "<strong>Caution</strong>" in html
    assert 'href="/?file=guide.md"' in html
    assert html.count('class="markdown-alert') == 1
    assert "[!UNKNOWN]" in html


def test_multiple_roots_are_isolated(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "README.md").write_text("# first", encoding="utf-8")
    (second / "README.md").write_text("# second\n[other](other.md) ![img](img.png)", encoding="utf-8")
    (second / "other.md").write_text("exclusive-search", encoding="utf-8")
    (second / "img.png").write_bytes(b"second image")
    client = TestClient(create_app([Library.open(first), Library.open(second)]))
    assert [item["id"] for item in client.get("/api/libraries").json()] == ["0", "1"]
    html = client.get("/api/document", params={"root": "1", "path": "README.md"}).json()["html"]
    assert "/?file=other.md&amp;root=1" in html
    assert "/api/image?path=img.png&amp;root=1" in html
    assert client.get("/api/image", params={"root": "1", "path": "img.png"}).content == b"second image"
    assert client.get("/api/image", params={"root": "0", "path": "img.png"}).status_code == 404
    assert client.get("/api/search", params={"root": "0", "q": "exclusive-search"}).json()["results"] == []
    assert len(client.get("/api/search", params={"root": "1", "q": "exclusive-search"}).json()["results"]) == 1
    for root in ("-1", "2", "01", "99999999999999999999999"):
        assert client.get("/api/files", params={"root": root}).status_code == 404
    assert client.get("/api/document", params={"root": "1", "path": "../README.md"}).status_code == 404


def test_diagram_isolation(library: Library) -> None:
    client = TestClient(create_app(library))
    diagram = client.get("/static/diagram.html")
    assert diagram.status_code == 200
    assert "connect-src 'none'" in diagram.headers["content-security-policy"]
    assert "script-src 'self'" in diagram.headers["content-security-policy"]
    assert "sandbox allow-scripts" in diagram.headers["content-security-policy"]
    html = render("```mermaid\nflowchart LR\nA --> B\n```", "README.md")
    assert 'class="language-mermaid"' in html
    assert "A --&gt; B" in html


def test_http_routes_and_isolation(library: Library, tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-secret.png"
    outside.write_bytes(b"secret")
    (tmp_path / "escape.png").symlink_to(outside)
    client = TestClient(create_app(library))
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/api/files").json()["initial"] == "README.md"
    response = client.get("/api/document", params={"path": "guide/intro.md"})
    assert response.status_code == 200 and "/?file=README.md#home" in response.json()["html"]
    assert client.get("/api/image", params={"path": "guide/image.png"}).content == b"image"
    assert client.get("/api/image", params={"path": "escape.png"}).status_code == 404
    assert client.get("/api/document", params={"path": "../README.md"}).status_code == 404
    assert client.get("/api/image", params={"path": "README.md"}).status_code == 404
    assert response.headers["x-content-type-options"] == "nosniff"


def test_cli_options_and_localhost_binding(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    runner = CliRunner()
    assert runner.invoke(app, ["--help"]).exit_code == 0
    assert runner.invoke(app, [str(library.root / "missing")]).exit_code != 0
    assert runner.invoke(app, [str(library.root), "--port", "0"]).exit_code != 0
    calls = []
    addresses = []

    class Listener:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def setsockopt(self, *args):
            pass

        def bind(self, address):
            addresses.append(address)

        def listen(self, backlog):
            pass

    def run(server, sockets):
        calls.append(
            (
                server.config.host,
                server.config.port,
                server.config.access_log,
                server.config.log_level,
            )
        )

    monkeypatch.setattr("mdreader.cli.socket.socket", lambda *args: Listener())
    monkeypatch.setattr("uvicorn.Server.run", run)
    monkeypatch.setattr("mdreader.cli.launch_browser", lambda url: pytest.fail("browser opened"))
    result = runner.invoke(app, [str(library.root), "--port", "9876", "--no-browser"])
    assert result.exit_code == 0, result.output
    assert calls == [("127.0.0.1", 9876, False, "warning")]
    assert addresses == [("127.0.0.1", 9876)]
    calls.clear()
    addresses.clear()
    result = runner.invoke(app, [str(library.root), "--no-browser"])
    assert result.exit_code == 0, result.output
    assert calls == [("127.0.0.1", 8765, False, "warning")]
    assert addresses == [("127.0.0.1", 8765)]
    calls.clear()
    addresses.clear()
    result = runner.invoke(app, [str(library.root), "--no-browser", "--verbose"])
    assert result.exit_code == 0, result.output
    assert calls == [("127.0.0.1", 8765, True, "info")]


def test_occupied_port(library: Library) -> None:
    with socket.socket() as sock:
        if os.name != "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        port = sock.getsockname()[1]
        result = CliRunner().invoke(app, [str(library.root), "--port", str(port), "--no-browser"])
    assert result.exit_code != 0
    assert "Cannot start server" in result.output


@pytest.mark.skipif(os.name == "nt", reason="SIGINT subprocess shutdown requires POSIX")
def test_restart_after_shutdown_with_keep_alive(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    process = subprocess.Popen(
        [
            sys.executable, "-c", "from mdreader.cli import app; app()",
            str(library.root), "--port", str(port), "--no-browser",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        deadline = time.monotonic() + 10
        while True:
            assert process.poll() is None, "Server exited before accepting connections"
            try:
                connection.request("GET", "/")
                break
            except OSError:
                connection.close()
                if time.monotonic() >= deadline:
                    pytest.fail("Server did not start")
                time.sleep(0.05)

        response = connection.getresponse()
        assert response.status == 200
        assert not response.will_close
        response.read()
        process.send_signal(signal.SIGINT)
        process.wait(timeout=10)
        connection.close()

        monkeypatch.setattr("uvicorn.Server.run", lambda server, sockets: None)
        result = CliRunner().invoke(app, [str(library.root), "--port", str(port), "--no-browser"])
        assert result.exit_code == 0, result.output
    finally:
        connection.close()
        if process.poll() is None:
            process.kill()
            process.wait()


def test_cli_opens_browser_after_server_starts(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    opened = threading.Event()
    urls = []

    class Listener:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def setsockopt(self, *args):
            pass

        def bind(self, address):
            pass

        def listen(self, backlog):
            pass

    def open_browser(url):
        urls.append(url)
        opened.set()
        return True

    def run(server, sockets):
        assert not opened.is_set()
        server.started = True
        assert opened.wait(timeout=3)

    monkeypatch.setattr("mdreader.cli.socket.socket", lambda *args: Listener())
    monkeypatch.setattr("mdreader.cli.launch_browser", open_browser)
    monkeypatch.setattr("uvicorn.Server.run", run)
    result = CliRunner().invoke(app, [str(library.root)])
    assert result.exit_code == 0, result.output
    assert urls == ["http://127.0.0.1:8765/"]


@pytest.mark.skipif(os.name == "nt", reason="Uses a POSIX browser launcher")
@pytest.mark.parametrize("exit_code", [0, 1])
def test_browser_launcher_suppresses_child_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str], exit_code: int
) -> None:
    browser = tmp_path / "browser"
    browser.write_text(f"#!/bin/sh\nprintf 'gio: Operation not supported\\n' >&2\nexit {exit_code}\n")
    browser.chmod(0o755)
    monkeypatch.setenv("BROWSER", str(browser))
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("TERM", raising=False)

    assert launch_browser("http://127.0.0.1:8765/") is (exit_code == 0)
    assert capfd.readouterr().err == ""


@pytest.mark.skipif(
    os.name == "nt" or sys.platform == "darwin", reason="Requires gio browser discovery"
)
def test_background_gio_errors_are_suppressed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    marker = tmp_path / "finished"
    browser = tmp_path / "gio"
    browser.write_text(
        '#!/bin/sh\nprintf "gio: Operation not supported\\n" >&2\nprintf done > "$MARKER"\nexit 1\n'
    )
    browser.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("DISPLAY", ":test")
    monkeypatch.setenv("MARKER", str(marker))
    monkeypatch.delenv("BROWSER", raising=False)
    monkeypatch.delenv("TERM", raising=False)

    launch_browser("http://127.0.0.1:8765/")
    deadline = time.monotonic() + 3
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert marker.exists()
    assert capfd.readouterr().err == ""


def test_browser_launcher_reports_process_start_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args, **kwargs):
        raise OSError("cannot start launcher")

    monkeypatch.setattr("mdreader.cli.subprocess.run", fail)
    assert not launch_browser("http://127.0.0.1:8765/")


def test_cli_browser_failure_reports_url(library: Library, monkeypatch: pytest.MonkeyPatch) -> None:
    attempted = threading.Event()
    echo = typer.echo

    def launch(url):
        return False

    def report(message, **kwargs):
        echo(message, **kwargs)
        if "Could not open browser" in message:
            attempted.set()

    def run(server, sockets):
        server.started = True
        assert attempted.wait(timeout=3)

    monkeypatch.setattr("mdreader.cli.launch_browser", launch)
    monkeypatch.setattr("mdreader.cli.typer.echo", report)
    monkeypatch.setattr("uvicorn.Server.run", run)
    class Listener:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def setsockopt(self, *args):
            pass

        def bind(self, address):
            pass

        def listen(self, backlog):
            pass

    monkeypatch.setattr("mdreader.cli.socket.socket", lambda *args: Listener())
    result = CliRunner().invoke(app, [str(library.root)])
    assert result.exit_code == 0, result.output
    assert "Could not open browser; visit http://127.0.0.1:8765/" in result.output


def test_cli_accepts_multiple_roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "README.md").write_text("first", encoding="utf-8")
    (second / "README.md").write_text("second", encoding="utf-8")
    observed = []

    def run(server, sockets):
        observed.extend(TestClient(server.config.app).get("/api/libraries").json())

    monkeypatch.setattr("uvicorn.Server.run", run)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    result = CliRunner().invoke(app, [str(first), str(second), "--port", str(port), "--no-browser"])
    assert result.exit_code == 0, result.output
    assert [root["name"] for root in observed] == ["first", "second"]
