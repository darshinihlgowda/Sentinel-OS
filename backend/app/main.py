"""FastAPI application entrypoint for SENTINEL OS."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import agents, approvals, audit, gateway, permissions, settings as settings_api, simulation
from app.config import get_settings
from app.database import init_db
from app.tools.workspace import init_workspace


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    init_workspace()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.sentinel_app_name,
        description="Zero-Trust Security Operating Layer for Autonomous AI Agents",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.sentinel_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["System"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": settings.sentinel_app_name}

    app.include_router(agents.router)
    app.include_router(permissions.router)
    app.include_router(approvals.router)
    app.include_router(gateway.router)
    app.include_router(audit.router)
    app.include_router(simulation.router)
    app.include_router(settings_api.router)
    return app


app = create_app()
