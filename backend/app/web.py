"""Serves the built website (frontend/dist) from the backend (Day 10, Windows install).

On the office PC one program answers everything on one address:
  /api/...        the API (unchanged)
  /assets/...     the website's script and style files (never change, cached for a year)
  anything else   index.html, so links like /complaints/12 open the right page

Switched on by WEB_DIST in .env (the folder made by `npm run build`). In development the
Vite server does this instead, so it stays off. Every response gets the same security
headers the Nginx setup used: no outside scripts, no framing, no type guessing.
"""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse

from app.errors import error_response

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
}


def add_security_headers(request: Request, response) -> None:
    for name, value in HEADERS.items():
        response.headers.setdefault(name, value)
    if request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")


def inside(folder: Path, relative: str) -> Path | None:
    """The file, only if it really is inside the folder (no ../ tricks) and exists."""
    try:
        path = (folder / relative).resolve()
    except (OSError, ValueError):
        return None
    if not path.is_relative_to(folder) or not path.is_file():
        return None
    return path


def install_website(app: FastAPI, dist: Path) -> None:
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        raise RuntimeError(f"WEB_DIST has no index.html: {dist} (run: npm run build)")
    assets = dist / "assets"

    @app.get("/assets/{name:path}", include_in_schema=False)
    def asset(name: str, request: Request):
        path = inside(assets, name)
        if path is None:
            return error_response(request, 404, "not_found", "Not found.")
        # Vite puts a content hash in every asset name, so a file never changes.
        return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.get("/{rest:path}", include_in_schema=False)
    def page(rest: str, request: Request):
        if rest == "api" or rest.startswith("api/"):
            return error_response(request, 404, "not_found", "Not found.")
        path = inside(dist, rest) if rest else None  # e.g. /favicon.svg
        return FileResponse(path or index, headers={"Cache-Control": "no-cache"})
