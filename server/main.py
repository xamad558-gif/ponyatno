"""The application: one process, both subsystems.

Routers of ``server/content`` and ``server/learner`` are added here as they are
written. ``/health`` says the process is alive; ``/ready`` says it can reach the
database. Neither needs a token.
"""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .admin.api import admin as admin_api
from .content.api import v1 as content_v1
from .content.api import v2 as content_v2
from .content.media import media as content_media
from .content.publishing import admin_content
from .core.db import get_session
from .core.errors import ApiError, install_error_handlers
from .core.settings import get_settings
from .learner.api import auth as learner_auth
from .learner.api import groups_router as learner_groups
from .learner.api import me_router as learner_me
from .web import install_web


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Понятно API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    app.include_router(content_v1)
    app.include_router(content_v2)
    app.include_router(content_media)
    app.include_router(learner_auth)
    app.include_router(learner_me)
    app.include_router(learner_groups)
    app.include_router(admin_api)
    app.include_router(admin_content)

    @app.get("/health", tags=["service"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["service"])
    def ready(session: Session = Depends(get_session)) -> dict[str, str]:
        try:
            session.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            raise ApiError(503, "not_ready", "The database is not reachable.") from exc
        return {"status": "ready"}

    # Last: its catch-all route must not shadow the API.
    install_web(app, settings.web_dist)
    return app


app = create_app()
