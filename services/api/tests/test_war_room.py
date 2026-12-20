def test_war_room_persists_mention_ack(client, demo_user):
    login = client.post(
        "/auth/login",
        json={"email": "demo@example.com", "password": "demo-password-change-me"},
    )
    assert login.status_code == 200
    ws = str(demo_user["workspace"].id)
    headers = {"X-Workspace-Id": ws}

    created = client.post("/war-room/conversations", json={"title": "Briefing", "kind": "war_room"}, headers=headers)
    assert created.status_code == 200
    conv_id = created.json()["id"]

    posted = client.post(
        f"/war-room/conversations/{conv_id}/messages",
        json={"body": "@Radar please scan trends"},
        headers=headers,
    )
    assert posted.status_code == 200
    assert posted.json()["mentions"] == ["radar"]

    messages = client.get(f"/war-room/conversations/{conv_id}/messages", headers=headers)
    assert messages.status_code == 200
    bodies = messages.json()
    assert len(bodies) == 2
    assert bodies[0]["author_type"] == "human"
    assert bodies[1]["author_type"] == "agent"
    assert bodies[1]["author_agent_key"] == "radar"
    assert bodies[1]["task_event"]["mode"] == "deterministic_mock"
