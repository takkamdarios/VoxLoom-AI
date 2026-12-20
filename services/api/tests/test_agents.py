from app.agents.registry import AGENTS, expected_agent_count


def test_registry_has_35_unique_agents():
    assert expected_agent_count() == 35
    keys = [a["agent_key"] for a in AGENTS]
    assert len(keys) == len(set(keys))
    names = [a["name"] for a in AGENTS]
    assert len(names) == len(set(names))


def test_list_agents_requires_auth(client):
    res = client.get("/agents", headers={"X-Workspace-Id": "00000000-0000-0000-0000-000000000001"})
    assert res.status_code == 401


def test_list_agents(client, demo_user):
    login = client.post(
        "/auth/login",
        json={"email": "demo@example.com", "password": "demo-password-change-me"},
    )
    assert login.status_code == 200
    ws_id = str(demo_user["workspace"].id)
    res = client.get("/agents", headers={"X-Workspace-Id": ws_id})
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 35
    assert {a["agent_key"] for a in data} == {a["agent_key"] for a in AGENTS}
