"""Serves the built frontend (strata/dist) from the API in production.

In development Vite serves the frontend and proxies /api here, so this is off
unless STATIC_DIR is set (the Docker image sets it). One origin for both keeps
cookies and the Google sign-in callback simple.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# Published albums: /@username/album-name → the lightweight public viewer.
PUBLIC_PAGE = re.compile(r"^@[a-z0-9_]{3,30}/[a-z0-9-]+/?$", re.IGNORECASE)
# Vite fingerprints everything in /assets, so those files never change.
IMMUTABLE = "public, max-age=31536000, immutable"
# HTML must be re-checked so a new deploy is picked up straight away.
REVALIDATE = "no-cache"


def mount_frontend(app: FastAPI, static_dir: str) -> None:
    root = Path(static_dir).resolve()
    index, viewer = root / "index.html", root / "view.html"
    if not index.is_file() or not viewer.is_file():
        raise RuntimeError(f"STATIC_DIR={static_dir} has no built frontend (run npm run build)")

    @app.middleware("http")
    async def cache_assets(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/assets/") and response.status_code == 200:
            response.headers["Cache-Control"] = IMMUTABLE
        return response

    app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not found")
        if PUBLIC_PAGE.match(path):
            return FileResponse(viewer, headers={"Cache-Control": REVALIDATE})
        if path:
            file = (root / path).resolve()
            if file.is_file() and file.is_relative_to(root) and file.suffix != ".html":
                return FileResponse(file)  # favicon and other files in public/
        # Everything else is a page of the app; the router in the browser handles it.
        return FileResponse(index, headers={"Cache-Control": REVALIDATE})
