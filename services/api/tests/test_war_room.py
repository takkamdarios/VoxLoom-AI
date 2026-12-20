import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.models.agent import AgentDefinition


def _login(client, demo_user):
    login = client.post(
        "/auth/login",
        json={"email": "demo@example.com", "password": "demo-password-change-me"},
    )
    assert login.status_code == 200
    return {"X-Workspace-Id": str(demo_user["workspace"].id)}


def test_loomcircle_persists_mention_reply(client, demo_user):
    headers = _login(client, demo_user)
    created = client.post(
        "/war-room/conversations", json={"title": "Briefing", "kind": "war_room"}, headers=headers
    )
    assert created.status_code == 200
    conv_id = created.json()["id"]

    posted = client.post(
        f"/war-room/conversations/{conv_id}/messages",
        json={"body": "@Radar please scan trends"},
        headers=headers,
    )
    assert posted.status_code == 200
    body = posted.json()
    assert "message" in body
    assert body["message"]["mentions"] == ["radar"]
    assert len(body["followups"]) == 1
    assert body["followups"][0]["author_type"] == "agent"
    assert body["followups"][0]["author_agent_key"] == "radar"
    assert body["followups"][0]["task_event"]["mode"] == "live"
    assert body["followups"][0]["event_kind"] == "agent_reply"
    assert body["followups"][0]["body"].startswith("Stub model reply")
    assert "label" not in body["followups"][0]["task_event"]

    messages = client.get(f"/war-room/conversations/{conv_id}/messages", headers=headers)
    assert messages.status_code == 200
    bodies = messages.json()
    assert len(bodies) == 2
    assert bodies[0]["author_type"] == "human"
    assert bodies[1]["author_type"] == "agent"


def test_unknown_mention_rejected_no_fake_agent(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "Reject", "kind": "war_room"}, headers=headers
    ).json()
    posted = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "@not_a_real_agent do something"},
        headers=headers,
    )
    assert posted.status_code == 200
    data = posted.json()
    assert data["followups"][0]["author_type"] == "system"
    assert data["followups"][0]["event_kind"] == "mention_rejected"
    assert data["followups"][0]["author_agent_key"] is None


def test_disabled_agent_rejected(client, demo_user, db_session):
    headers = _login(client, demo_user)
    agent = db_session.query(AgentDefinition).filter_by(agent_key="partner").one()
    agent.allowed_tools = list(agent.allowed_tools or []) + ["__disabled__"]
    db_session.commit()

    conv = client.post(
        "/war-room/conversations", json={"title": "Disabled", "kind": "war_room"}, headers=headers
    ).json()
    posted = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "@partner please help"},
        headers=headers,
    )
    assert posted.status_code == 200
    assert posted.json()["followups"][0]["event_kind"] == "mention_rejected"


def test_multiple_valid_mentions_all_ack(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "Team", "kind": "war_room"}, headers=headers
    ).json()
    posted = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "@radar and @atlas please coordinate"},
        headers=headers,
    )
    data = posted.json()
    keys = {f["author_agent_key"] for f in data["followups"]}
    assert keys == {"radar", "atlas"}


def test_idempotent_client_message_id(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "Idem", "kind": "war_room"}, headers=headers
    ).json()
    cid = str(uuid.uuid4())
    r1 = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "@radar once", "client_message_id": cid},
        headers=headers,
    )
    r2 = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "@radar once", "client_message_id": cid},
        headers=headers,
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["message"]["id"] == r2.json()["message"]["id"]
    msgs = client.get(f"/war-room/conversations/{conv['id']}/messages", headers=headers).json()
    humans = [m for m in msgs if m["author_type"] == "human"]
    assert len(humans) == 1


def test_sequence_unique_and_ordered(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "Seq", "kind": "war_room"}, headers=headers
    ).json()
    for i in range(5):
        client.post(
            f"/war-room/conversations/{conv['id']}/messages",
            json={"body": f"msg {i}"},
            headers=headers,
        )
    msgs = client.get(f"/war-room/conversations/{conv['id']}/messages", headers=headers).json()
    seqs = [m["sequence"] for m in msgs]
    assert seqs == sorted(seqs)
    assert len(seqs) == len(set(seqs))


def test_workspace_isolation_messages(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "Private", "kind": "war_room"}, headers=headers
    ).json()
    other_headers = {"X-Workspace-Id": str(demo_user["other"].id)}
    # User is not a member of other — tenancy should reject
    res = client.get(f"/war-room/conversations/{conv['id']}/messages", headers=other_headers)
    assert res.status_code in {403, 404}


def test_agent_dm_routes_without_mention(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations",
        json={"title": "Radar DM", "kind": "agent_dm", "participant_agent_keys": ["radar"]},
        headers=headers,
    ).json()
    assert conv["kind"] == "agent_dm"
    posted = client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "hello without mention"},
        headers=headers,
    )
    assert posted.status_code == 200
    assert posted.json()["followups"][0]["author_agent_key"] == "radar"


def test_pin_and_archive(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "PinMe", "kind": "war_room"}, headers=headers
    ).json()
    patched = client.patch(
        f"/war-room/conversations/{conv['id']}",
        json={"pinned": True, "archived": True},
        headers=headers,
    )
    assert patched.status_code == 200
    data = patched.json()
    assert data["pinned"] is True
    assert data["archived_at"] is not None


def test_pagination_limit(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "Page", "kind": "war_room"}, headers=headers
    ).json()
    for i in range(12):
        client.post(
            f"/war-room/conversations/{conv['id']}/messages",
            json={"body": f"m{i}"},
            headers=headers,
        )
    page1 = client.get(
        f"/war-room/conversations/{conv['id']}/messages?after_sequence=0&limit=5", headers=headers
    ).json()
    assert len(page1) == 5
    last = page1[-1]["sequence"]
    page2 = client.get(
        f"/war-room/conversations/{conv['id']}/messages?after_sequence={last}&limit=5", headers=headers
    ).json()
    assert page2[0]["sequence"] == last + 1


def test_sse_events_stream(client, demo_user):
    headers = _login(client, demo_user)
    conv = client.post(
        "/war-room/conversations", json={"title": "SSE", "kind": "war_room"}, headers=headers
    ).json()
    client.post(
        f"/war-room/conversations/{conv['id']}/messages",
        json={"body": "ping"},
        headers=headers,
    )
    with client.stream(
        "GET",
        f"/war-room/conversations/{conv['id']}/events?after_sequence=0",
        headers=headers,
    ) as res:
        assert res.status_code == 200
        # Read a chunk from the stream
        chunk = b""
        for part in res.iter_bytes():
            chunk += part
            if b"event:" in chunk:
                break
        assert b"event:" in chunk
