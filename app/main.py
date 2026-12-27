"""FastAPI entry point. Run with: uvicorn app.main:app"""

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.limits import RateLimit
from app.api.routes import chat, owner
from app.api.routes.health import router as health_router
from app.core.config import Settings, settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.runtime import Runtime

WEB = Path(__file__).parent / "web"


def create_app(config: Settings = settings, runtime: Runtime | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info(f"Starting {config.app_name} v{config.app_version}")
        if runtime is None:
            app.state.runtime = Runtime(config)
            threading.Thread(target=app.state.runtime.warm_up, daemon=True).start()
        yield
        logger.info(f"Stopping {config.app_name}")

    app = FastAPI(title=config.app_name, version=config.app_version, debug=config.debug, lifespan=lifespan)
    app.state.runtime = runtime
    app.state.owner_sessions = set()
    app.state.chat_locks = {}
    app.state.new_lock = threading.Lock
    app.state.chat_limit = RateLimit(config.messages_per_minute)
    app.state.start_limit = RateLimit(20)
    app.state.login_limit = RateLimit(5)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(chat.router)
    app.include_router(owner.open_router)
    app.include_router(owner.router)
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/", include_in_schema=False)
    def chat_page():
        return FileResponse(WEB / "chat.html")

    @app.get("/owner", include_in_schema=False)
    def owner_page():
        return FileResponse(WEB / "owner.html")

    return app


app = create_app()
