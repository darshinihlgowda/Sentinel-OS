from dotenv import load_dotenv
load_dotenv()
"""FastAPI application entrypoint for SENTINEL OS."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    agents,
    ai_agent,
    approvals,
    audit,
    gateway,
    permissions,
    settings as settings_api,
    simulation,
)
from app.config import get_settings, validate_security_config
from app.core.audit import verify_audit_integrity
from app.database import get_db, init_db
from app.tools.workspace import init_workspace


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sentinel_os")


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_security_config()
    init_db()
    init_workspace()
    settings = get_settings()
    logger.info(
        "SENTINEL OS started (env=%s, model=%s, gemini_configured=%s)",
        settings.sentinel_env,
        settings.sentinel_llm_model,
        bool(settings.resolved_gemini_key()),
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.sentinel_app_name,
        description="Zero-Trust Security Operating Layer for Autonomous AI Agents",
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.sentinel_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def sanitized_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error processing %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal security gateway error"},
        )

    @app.get("/health", tags=["System"])
    def health_check() -> dict:
        with get_db() as conn:
            integrity = verify_audit_integrity(conn)
        return {
            "status": "ok",
            "service": settings.sentinel_app_name,
            "environment": settings.sentinel_env,
            "audit_chain_intact": integrity["intact"],
            "ai_provider_configured": bool(settings.resolved_gemini_key()),
        }

    app.include_router(agents.router)
    app.include_router(ai_agent.router)
    app.include_router(permissions.router)
    app.include_router(approvals.router)
    app.include_router(gateway.router)
    app.include_router(audit.router)
    app.include_router(simulation.router)
    app.include_router(settings_api.router)
    return app


app = create_app()
