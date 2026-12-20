"""Local smoke: register a disposable user, assert 35 agents + empty overview (no demo metrics)."""

from __future__ import annotations

import uuid

import httpx

c = httpx.Client(base_url="http://localhost:8010", timeout=20)
email = f"smoke.{uuid.uuid4().hex[:10]}@example.com"
password = "smoke-password-change-me"

r = c.post(
    "/auth/register",
    json={
        "email": email,
        "password": password,
        "display_name": "Smoke User",
        "workspace_name": "Smoke Workspace",
        "timezone": "Europe/Brussels",
    },
)
print("register", r.status_code)
assert r.status_code == 200, r.text
me = r.json()
ws = me["workspaces"][0]["id"]
print("ws", ws, "is_demo", me["workspaces"][0]["is_demo"])
assert me["workspaces"][0]["is_demo"] is False
h = {"X-Workspace-Id": ws}
agents = c.get("/agents", headers=h)
print("agents", agents.status_code, len(agents.json()))
assert len(agents.json()) == 35
ov = c.get("/overview", headers=h)
print("overview", ov.status_code)
body = ov.json()
assert body["demo_metrics"] is None, "fresh workspace must not show demo metrics"
assert body["agent_count"] == 35
conns = c.get("/connections", headers=h)
print("connections", conns.status_code, len(conns.json()))
assert conns.status_code == 200
assert all(row["status"] == "disconnected" for row in conns.json())
rooms = c.get("/war-room/conversations", headers=h)
print("rooms", rooms.status_code, len(rooms.json()))
assert rooms.status_code == 200 and rooms.json() == []
print("SMOKE_OK")
