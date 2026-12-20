"""LoomCircle agent runtime: honest unavailable without a key, real model content with one."""

from __future__ import annotations

import pytest

from app.models.agent import AgentTask, TaskStatus
from app.services import agent_runtime

pytestmark = pytest.mark.real_agent_runtime  # opt out of the conftest stub; tests mock HTTP themselves


def _login(client, demo_user):
    login = client.post(
        "/auth/login",
        json={"email": "demo@example.com", "password": "demo-password-change-me"},
    )
    assert login.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def _room(client, headers, kind="war_room", **extra):
    res = client.post("/loomcircle/conversations", json={"title": "Runtime", "kind": kind, **extra}, headers=headers)
    assert res.status_code == 200
    return res.json()["id"]


def _post(client, headers, conv_id, body):
    res = client.post(f"/loomcircle/conversations/{conv_id}/messages", json={"body": body}, headers=headers)
    assert res.status_code == 200
    return res.json()


def test_no_key_returns_honest_system_message_not_fake_agent(client, demo_user, db_session):
    headers = _login(client, demo_user)
    conv = _room(client, headers)
    out = _post(client, headers, conv, "@radar @atlas please scan trends")

    assert len(out["followups"]) == 1  # one notice, not one fake reply per agent
    notice = out["followups"][0]
    assert notice["author_type"] == "system"
    assert notice["author_agent_key"] is None
    assert notice["event_kind"] == "ai_unavailable"
    assert "OPENAI_API_KEY" in notice["body"]
    assert "not configured" in notice["body"]
    assert notice["task_event"]["mode"] == "unavailable"
    assert notice["task_event"]["agent_keys"] == ["radar", "atlas"]
    assert "label" not in notice["task_event"]  # never a TEST SIMULATION pretending to be the agent
    assert "acknowledged" not in notice["body"].lower()
    assert db_session.query(AgentTask).count() == 0  # nothing ran, so no task


def test_with_mocked_openai_real_content_is_used(client, demo_user, db_session, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-runtime-key-0000")
    seen: dict = {}

    def fake_completion(config, messages, *, timeout_seconds):
        seen["config"] = config
        seen["messages"] = messages
        return {
            "model": "gpt-test",
            "choices": [{"message": {"content": "Three rising audio trends this week."}}],
            "usage": {"total_tokens": 42},
        }

    monkeypatch.setattr(agent_runtime, "_chat_completion", fake_completion)
    headers = _login(client, demo_user)
    conv = _room(client, headers)
    out = _post(client, headers, conv, "@radar what is trending?")

    reply = out["followups"][0]
    assert reply["author_type"] == "agent"
    assert reply["author_agent_key"] == "radar"
    assert reply["event_kind"] == "agent_reply"
    assert reply["body"] == "Three rising audio trends this week."
    assert reply["task_event"]["mode"] == "live"
    assert reply["task_event"]["model"] == "gpt-test"

    # The agent's catalog system prompt and the conversation context reached the model.
    assert seen["config"].api_key == "sk-test-runtime-key-0000"
    assert seen["messages"][0]["role"] == "system"
    assert "You are Radar." in seen["messages"][0]["content"]
    assert seen["messages"][-1]["role"] == "user"
    assert "@radar what is trending?" in seen["messages"][-1]["content"]

    task = db_session.query(AgentTask).one()
    assert task.status == TaskStatus.succeeded and task.payload["usage"] == {"total_tokens": 42}
    assert "sk-test-runtime-key" not in str(reply)


def test_provider_failure_is_reported_honestly_without_leaking_key(client, demo_user, db_session, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-runtime-key-0000")

    def failing(config, messages, *, timeout_seconds):
        raise agent_runtime.AgentRuntimeError("auth_failure", "The AI provider rejected the API key.")

    monkeypatch.setattr(agent_runtime, "_chat_completion", failing)
    headers = _login(client, demo_user)
    conv = _room(client, headers)
    out = _post(client, headers, conv, "@radar hello")

    err = out["followups"][0]
    assert err["author_type"] == "system" and err["event_kind"] == "agent_error"
    assert err["task_event"]["code"] == "auth_failure"
    assert "No agent response was fabricated" in err["body"]
    assert "sk-test-runtime-key" not in str(out)
    assert db_session.query(AgentTask).one().status == TaskStatus.failed


def test_dm_uses_history_and_keeps_aliases(client, demo_user, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-runtime-key-0000")
    calls: list[list[dict]] = []

    def fake_completion(config, messages, *, timeout_seconds):
        calls.append(messages)
        return {"choices": [{"message": {"content": f"reply {len(calls)}"}}]}

    monkeypatch.setattr(agent_runtime, "_chat_completion", fake_completion)
    headers = _login(client, demo_user)
    conv = _room(client, headers, kind="agent_dm", participant_agent_keys=["radar"])
    _post(client, headers, conv, "first question")
    out = _post(client, headers, conv, "second question")

    assert out["followups"][0]["body"] == "reply 2"
    roles = [m["role"] for m in calls[1]]
    assert roles == ["system", "user", "assistant", "user"]  # prior turn is included as context
    # Legacy /war-room prefix serves the same handlers.
    legacy = client.get(f"/war-room/conversations/{conv}/messages", headers=headers)
    assert legacy.status_code == 200 and len(legacy.json()) == 4


def test_simulation_mode_is_explicit_opt_in_and_labelled(client, demo_user, monkeypatch):
    monkeypatch.setenv("AGENT_RUNTIME_MODE", "simulation")
    headers = _login(client, demo_user)
    conv = _room(client, headers)
    out = _post(client, headers, conv, "@radar hi")
    ev = out["followups"][0]["task_event"]
    assert ev["mode"] == "deterministic_mock" and ev["label"] == "TEST SIMULATION"


def test_resolve_execution_prefers_workspace_byok(db_session, demo_user, monkeypatch):
    from app.services.provider_creds import save_credentials

    ws = demo_user["workspace"].id
    assert agent_runtime.resolve_execution(db_session, ws) == (agent_runtime.MODE_UNAVAILABLE, None)

    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-key")
    mode, cfg = agent_runtime.resolve_execution(db_session, ws)
    assert mode == agent_runtime.MODE_LIVE and cfg.source == "env"

    save_credentials(db_session, ws, "openai", {"OPENAI_API_KEY": "sk-workspace-key"})
    mode, cfg = agent_runtime.resolve_execution(db_session, ws)
    assert mode == agent_runtime.MODE_LIVE and cfg.source == "workspace" and cfg.api_key == "sk-workspace-key"
    assert "sk-workspace-key" not in repr(cfg)
