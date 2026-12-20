from __future__ import annotations

import subprocess
import uuid
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

# Load services/api/.env into os.environ so provider adapters (TIKTOK_*, META_*, …) see values.
# Does not override variables already set in the process environment.
_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(_ENV_FILE, override=False)

from app.config import get_settings
from app.db import SessionLocal
from app.routers import (
    agents,
    alerts,
    auth,
    brand,
    connections,
    metrics,
    notifications,
    permissions,
    social,
    war_room,
    webhooks,
    workspaces,
)
from app.schemas import HealthOut, ReadyOut

settings = get_settings()

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
    response: Response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    return response


@lru_cache
def _build_revision() -> str:
    """APP_BUILD_REVISION (via settings) wins; otherwise git short SHA; otherwise "unknown"."""
    if settings.app_build_revision:
        return settings.app_build_revision
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(
        status="ok",
        app=settings.app_name,
        env=settings.app_env,
        external_writes_enabled=settings.external_writes_enabled,
        version=settings.app_version,
        build_revision=_build_revision(),
        api_contract_version=settings.api_contract_version,
    )


def _check_postgres() -> str:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return "ok"
    except Exception:  # noqa: BLE001 — readiness must report, never raise
        return "unavailable"


def _check_redis() -> str:
    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_url, socket_connect_timeout=1, socket_timeout=1
        )
        try:
            client.ping()
        finally:
            client.close()
        return "ok"
    except Exception:  # noqa: BLE001
        return "unavailable"


@app.get("/ready", response_model=ReadyOut)
def ready() -> JSONResponse:
    """Postgres is required. Redis is required only when APP_ENV=production (else "degraded")."""
    postgres = _check_postgres()
    redis_state = _check_redis()
    is_production = settings.app_env.lower() == "production"
    if redis_state != "ok" and not is_production:
        redis_state = "degraded"

    checks = {"postgres": postgres, "redis": redis_state}
    ok = postgres == "ok" and redis_state in ("ok", "degraded")
    body = ReadyOut(status="ready" if ok else "not_ready", checks=checks)
    return JSONResponse(status_code=200 if ok else 503, content=body.model_dump())


app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(agents.router)
app.include_router(brand.router)
app.include_router(metrics.router)
app.include_router(connections.router)
app.include_router(social.router)
app.include_router(webhooks.router)
app.include_router(war_room.loomcircle_router)  # canonical: /loomcircle/*
app.include_router(war_room.router)  # compatibility alias: /war-room/* (same handlers)
app.include_router(permissions.router)
app.include_router(alerts.router)
app.include_router(notifications.router)
