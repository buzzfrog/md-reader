"""FastAPI application for browsing a local Markdown library."""

from importlib.resources import files as package_files

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pygments.formatters import HtmlFormatter

from mdreader.files import (
    IMAGE_EXTENSIONS,
    MARKDOWN_EXTENSIONS,
    Library,
    discover,
    search_library,
)
from mdreader.renderer import render

STATIC = package_files("mdreader").joinpath("static")


def create_app(library: Library | list[Library]) -> FastAPI:
    """Create an application restricted to the selected libraries."""
    libraries = [library] if isinstance(library, Library) else library
    if not libraries:
        raise ValueError("At least one library is required.")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        if request.url.path == "/static/diagram.html":
            response.headers["Content-Security-Policy"] = (
                "sandbox allow-scripts; frame-ancestors 'self'; "
                "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                "img-src data:; connect-src 'none'; object-src 'none'; "
                "base-uri 'none'; form-action 'none'"
            )
        else:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' https: http:; "
                "style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'"
            )
        return response

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return STATIC.joinpath("index.html").read_text(encoding="utf-8")

    def select_library(root: str) -> Library:
        if not root.isascii() or not root.isdecimal() or len(root) > 8:
            raise HTTPException(status_code=404, detail="Unknown root.")
        index = int(root)
        if str(index) != root or index >= len(libraries):
            raise HTTPException(status_code=404, detail="Unknown root.")
        return libraries[index]

    @app.get("/api/libraries")
    def list_libraries() -> list[dict[str, str]]:
        return [
            {"id": str(index), "name": item.root.name or str(item.root), "initial": item.initial}
            for index, item in enumerate(libraries)
        ]

    @app.get("/api/files")
    def list_files(root: str = "0") -> dict[str, object]:
        library = select_library(root)
        return {"files": discover(library.root), "initial": library.initial}

    @app.get("/api/highlight.css")
    def highlight_styles() -> Response:
        light = HtmlFormatter(style="friendly").get_style_defs(".syntax pre")
        dark = HtmlFormatter(style="github-dark").get_style_defs("body.dark .syntax pre")
        return Response(light + "\n" + dark, media_type="text/css")

    @app.get("/api/search")
    def search(q: str = Query(..., min_length=1, max_length=500), root: str = "0") -> dict[str, object]:
        library = select_library(root)
        try:
            return search_library(library, q)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/document")
    def document(path: str = Query(...), root: str = "0") -> dict[str, str]:
        library = select_library(root)
        try:
            file = library.resolve(path, MARKDOWN_EXTENSIONS)
            text = file.read_text(encoding="utf-8")
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (OSError, UnicodeError) as exc:
            raise HTTPException(status_code=400, detail="Unable to read Markdown as UTF-8.") from exc
        return {"path": path, "html": render(text, path, root=root)}

    @app.get("/api/image")
    def image(path: str = Query(...), root: str = "0") -> Response:
        library = select_library(root)
        try:
            file = library.resolve(path, IMAGE_EXTENSIONS)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return FileResponse(file)

    return app
