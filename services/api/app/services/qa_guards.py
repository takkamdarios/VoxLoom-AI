"""Guards that keep QA/mock hooks off ordinary production routes (AUD-01)."""

from __future__ import annotations

import os

from fastapi import HTTPException

from app.config import get_settings

_LOCAL_ENVS = frozenset({"test", "qa", "development", "dev", "local"})
_PROD_ENVS = frozenset({"production", "prod", "staging"})


def connection_mocks_allowed() -> bool:
    """Mock connect / simulate / qa_run_id never on production/staging routes (AUD-01).

    Local/test/qa environments may use mocks. Production requires an explicit
    VOXLOOM_QA_ALLOW=1 *and* a non-production APP_ENV (belt-and-suspenders).
    """
    env = get_settings().app_env.lower().strip()
    if env in _PROD_ENVS:
        return False
    if env in _LOCAL_ENVS:
        return True
    flag = (os.environ.get("VOXLOOM_QA_ALLOW") or "").strip().lower()
    return flag in {"1", "true", "yes", "on"}


def assert_connection_mocks_allowed(*, mode: str, simulate: object | None, qa_run_id: str | None) -> None:
    needs_qa = mode == "mock" or simulate is not None or bool(qa_run_id)
    if not needs_qa:
        return
    if connection_mocks_allowed():
        return
    raise HTTPException(
        status_code=403,
        detail={
            "code": "QA_HOOKS_FORBIDDEN",
            "message": (
                "Mock connect, simulate, and qa_run_id are unavailable on ordinary routes. "
                "Use APP_ENV=test|qa or set VOXLOOM_QA_ALLOW=1 in an isolated QA environment."
            ),
        },
    )
