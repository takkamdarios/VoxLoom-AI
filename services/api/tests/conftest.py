from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Force test DB — do not use setdefault (a developer shell may already export Postgres).
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["AUTH_SECRET"] = "test-secret"
os.environ["DEMO_WORKSPACE_ENABLED"] = "true"
os.environ["APP_ENV"] = "test"
os.environ.setdefault("VOXLOOM_QA_ALLOW", "1")

from app.config import get_settings

get_settings.cache_clear()

from app.agents.registry import AGENTS
from app.db import Base, get_db
from app.main import app
from app.models.agent import AgentDefinition
from app.models.ayrshare import AyrshareWebhookEvent, SocialLinkSession, SocialProviderProfile  # noqa: F401
from app.models.oauth import ConnectionSecret, OAuthAuthorizationAttempt, OAuthState  # noqa: F401 — register metadata
from app.models.notification_preference import NotificationChannelPreference  # noqa: F401
from app.models.provider_credential import WorkspaceProviderCredential  # noqa: F401
from app.models.user import Membership, Role, User, Workspace
from app.security import hash_password

# Rebind engine if app.db was imported with a stale settings cache in rare cases.
import app.db as app_db
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

_test_engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
app_db.engine = _test_engine
app_db.SessionLocal = sessionmaker(bind=_test_engine, autocommit=False, autoflush=False)


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "real_agent_runtime: run the real agent_runtime (no stubbed OpenAI) for this test/module"
    )


@pytest.fixture(autouse=True)
def _stub_agent_runtime(request, monkeypatch):
    """Never hit the real OpenAI API from tests; default to a deterministic stub model.

    Tests marked `real_agent_runtime` get the untouched runtime with no key in the environment
    (they patch `_chat_completion` themselves).
    """
    from app.services import agent_runtime

    monkeypatch.delenv("AGENT_RUNTIME_MODE", raising=False)
    if request.node.get_closest_marker("real_agent_runtime"):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        return
    cfg = agent_runtime.OpenAIConfig(api_key="sk-test-stub", model="stub-model", source="env")

    def fake_completion(config, messages, *, timeout_seconds):
        # Never echo user content (prompt-injection tests assert nothing leaks back verbatim).
        reply = f"Stub model reply ({len(messages)} context messages)."
        return {"model": config.model, "choices": [{"message": {"content": reply}}]}

    monkeypatch.setattr(agent_runtime, "resolve_openai_config", lambda db, workspace_id: cfg)
    monkeypatch.setattr(agent_runtime, "_chat_completion", fake_completion)


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    session = Session()
    for spec in AGENTS:
        session.add(
            AgentDefinition(
                id=uuid.uuid4(),
                agent_key=spec["agent_key"],
                name=spec["name"],
                department=spec["department"],
                role_description=spec["role_description"],
                system_instruction=spec["system_instruction"],
                allowed_tools=spec["allowed_tools"],
                supervisor_key=spec.get("supervisor_key"),
                requires_review=spec.get("requires_review", True),
                sort_order=spec["sort_order"],
                input_schema={},
                output_schema={},
            )
        )
    session.commit()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    def _override():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def demo_user(db_session):
    user = User(
        id=uuid.uuid4(),
        email="demo@example.com",
        password_hash=hash_password("demo-password-change-me"),
        display_name="Demo Creator",
    )
    workspace = Workspace(
        id=uuid.uuid4(),
        name="VoxLoom DEMO",
        slug="demo",
        timezone="Europe/Brussels",
        is_demo=True,
    )
    other = Workspace(
        id=uuid.uuid4(),
        name="Other",
        slug="other",
        timezone="Europe/Brussels",
        is_demo=False,
    )
    db_session.add_all([user, workspace, other])
    db_session.flush()
    db_session.add(Membership(id=uuid.uuid4(), workspace_id=workspace.id, user_id=user.id, role=Role.owner))
    db_session.commit()
    return {"user": user, "workspace": workspace, "other": other}
