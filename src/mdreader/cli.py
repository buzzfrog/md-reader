"""Command-line entry point for the Markdown reader."""

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Annotated

import typer
import uvicorn

from mdreader.files import Library
from mdreader.server import create_app

app = typer.Typer(add_completion=False)


def launch_browser(url: str) -> bool:
    """Open the browser without letting launcher diagnostics reach the terminal."""
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-c",
                "import sys, webbrowser; sys.exit(0 if webbrowser.open(sys.argv[1]) else 1)",
                url,
            ],
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return False
    return result.returncode == 0


@app.command()
def main(
    path: Annotated[list[Path], typer.Argument(help="Markdown files or directories to browse.")],
    port: Annotated[int, typer.Option(min=1, max=65535, help="Local server port.")] = 8765,
    no_browser: Annotated[bool, typer.Option(help="Do not open a browser.")] = False,
    verbose: Annotated[bool, typer.Option(help="Show server startup and access logs.")] = False,
) -> None:
    """Browse Markdown files in a local web browser."""
    try:
        libraries = [Library.open(item) for item in path]
    except ValueError as exc:
        raise typer.BadParameter(str(exc), param_hint="PATH") from exc
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(libraries),
            host="127.0.0.1",
            port=port,
            access_log=verbose,
            log_level="info" if verbose else "warning",
        )
    )
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        try:
            if os.name != "nt":
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", port))
            listener.listen(128)
        except OSError as exc:
            typer.echo(f"Cannot start server on 127.0.0.1:{port}: {exc}", err=True)
            raise typer.Exit(1) from exc
        url = f"http://127.0.0.1:{port}/"
        typer.echo(f"Serving {len(libraries)} selected root(s) at {url}")
        if not no_browser:
            def open_browser() -> None:
                while not server.started and not server.should_exit:
                    time.sleep(0.05)
                if server.started and not launch_browser(url):
                    typer.echo(f"Could not open browser; visit {url}", err=True)

            threading.Thread(target=open_browser, daemon=True).start()
        try:
            server.run(sockets=[listener])
        except OSError as exc:
            typer.echo(f"Server failed: {exc}", err=True)
            raise typer.Exit(1) from exc
