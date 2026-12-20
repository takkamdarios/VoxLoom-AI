import httpx

c = httpx.Client(base_url="http://localhost:8010", timeout=20)
r = c.post("/auth/login", json={"email": "demo@example.com", "password": "demo-password-change-me"})
print("login", r.status_code)
assert r.status_code == 200, r.text
me = r.json()
ws = me["workspaces"][0]["id"]
print("ws", ws, "is_demo", me["workspaces"][0]["is_demo"])
h = {"X-Workspace-Id": ws}
agents = c.get("/agents", headers=h)
print("agents", agents.status_code, len(agents.json()))
assert len(agents.json()) == 35
ov = c.get("/overview", headers=h)
print("overview", ov.status_code)
dm = ov.json()["demo_metrics"]
print("views", dm["total_views"], "eng", dm["engagement_by_views_pct"], "reply", dm["reply_rate_pct"])
assert dm["total_views"] == 64800
assert dm["engagement_by_views_pct"] == 6.73
assert dm["reply_rate_pct"] == 76.67
print("SMOKE_OK")
