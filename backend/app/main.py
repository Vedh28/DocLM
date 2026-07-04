import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.infrastructure.db.session import init_db


def create_app() -> FastAPI:
    configure_logging()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            init_db()
        except Exception as exc:  # noqa: BLE001
            logging.getLogger(__name__).warning("Database bootstrap skipped: %s", exc)
        yield

    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "name": settings.app_name,
            "status": "running",
            "health": "/api/v1/health",
            "docs": "/docs",
        }

    app.include_router(api_router, prefix="/api/v1")

    return app


app = create_app()
