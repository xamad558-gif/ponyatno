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

from .core.db import get_session
from .core.errors import ApiError, install_error_handlers
from .core.settings import get_settings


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

    return app


app = create_app()
