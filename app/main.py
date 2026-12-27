"""FastAPI entry point. Run with: uvicorn app.main:app"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.core.config import Settings, settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger


def create_app(config: Settings = settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        logger.info(f"Starting {config.app_name} v{config.app_version}")
        yield
        logger.info(f"Stopping {config.app_name}")

    app = FastAPI(title=config.app_name, version=config.app_version, debug=config.debug, lifespan=lifespan)
    register_exception_handlers(app)
    app.include_router(health_router)
    return app


app = create_app()
