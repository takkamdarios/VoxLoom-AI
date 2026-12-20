from __future__ import annotations

import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

# Load services/api/.env into os.environ so provider adapters (TIKTOK_*, META_*, …) see values.
# Does not override variables already set in the process environment.
_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(_ENV_FILE, override=False)

from app.config import get_settings
from app.routers import agents, alerts, auth, brand, connections, metrics, permissions, war_room, workspaces
from app.schemas import HealthOut

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")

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


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(
        status="ok",
        app=settings.app_name,
        env=settings.app_env,
        external_writes_enabled=settings.external_writes_enabled,
    )


app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(agents.router)
app.include_router(brand.router)
app.include_router(metrics.router)
app.include_router(connections.router)
app.include_router(war_room.router)
app.include_router(permissions.router)
app.include_router(alerts.router)
