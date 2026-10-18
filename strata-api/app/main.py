import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes import albums, auth, me, media, public, storage
from app.core.config import get_settings
from app.db.session import dispose_engine
from app.frontend import mount_frontend

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Strata API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    allowed_origins = [settings.frontend_url.rstrip("/")]

    @app.middleware("http")
    async def reject_cross_site_writes(request: Request, call_next):
        # Defence in depth on top of SameSite=Lax cookies: browsers always send
        # Origin on cross-origin writes, so refuse any we don't recognise.
        origin = request.headers.get("origin")
        if (
            request.method in _UNSAFE_METHODS
            and origin
            and origin.rstrip("/") not in allowed_origins
        ):
            return JSONResponse({"detail": "Cross-site request blocked"}, status_code=403)
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Short-lived signed cookie that holds OAuth state/PKCE verifier during sign-in.
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret,
        session_cookie="strata_oauth",
        max_age=600,
        same_site="lax",
        https_only=settings.cookie_secure,
    )

    routers = (auth, me, storage, media, albums, public)
    for module in routers:
        app.include_router(module.router, prefix="/api")

    # Which commit is running (Render sets RENDER_GIT_COMMIT), so a deploy can be checked.
    version = (os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("APP_VERSION") or "dev")[:12]

    @app.get("/api/health", tags=["meta"])
    async def health():
        return {"status": "ok", "version": version}

    # Production: the same server also serves the built frontend.
    if settings.static_dir:
        mount_frontend(app, settings.static_dir)
        app.add_middleware(GZipMiddleware, minimum_size=1024)

    return app


app = create_app()
