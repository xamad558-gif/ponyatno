"""The built web client, served by the API itself.

With ``WEB_DIST`` pointing at ``web/dist`` the one process answers both the
client and the API, so the demonstration needs a single service and the
browser sees a single origin (no CORS, no proxy). Without it nothing is
added: in development Vite serves the client and proxies ``/api``.

Files in ``dist`` are returned as they are; any other path that is not the
API's loads ``index.html``, so client routes such as ``/learn/lesson/27``
open the app. Unknown ``/api`` and ``/media`` paths stay 404.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from .core.errors import ApiError

# Paths owned by the API: never answered with the client.
_API_PREFIXES = ("api/", "media/", "docs", "redoc", "openapi.json", "health", "ready")


def install_web(app: FastAPI, dist: str | None) -> None:
    if not dist:
        return
    root = Path(dist).resolve()
    index = root / "index.html"
    if not index.is_file():
        raise RuntimeError(f"WEB_DIST={dist} has no index.html; build the client first")

    @app.get("/{path:path}", include_in_schema=False)
    def client(path: str) -> FileResponse:
        if path.startswith(_API_PREFIXES):
            raise ApiError(404, "not_found", "Not found.")
        target = (root / path).resolve()
        if path and target.is_file() and target.is_relative_to(root):
            # Hashed assets never change; the rest (index, service worker) must
            # be fetched again so a new deployment reaches the browser.
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            return FileResponse(target, headers={"Cache-Control": cache})
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
