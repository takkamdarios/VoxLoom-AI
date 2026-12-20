from app.services.demo_metrics import compute_demo_metrics


def test_demo_fixture_math():
    m = compute_demo_metrics()
    assert m["total_views"] == 64800
    assert m["interactions"] == 4360
    assert m["engagement_by_views_pct"] == 6.73
    assert m["reply_rate_pct"] == 76.67
    assert m["pending_actions"] == 28
    assert m["is_demo"] is True


def test_demo_metrics_endpoint_only_on_demo_workspace(client, demo_user):
    client.post(
        "/auth/login",
        json={"email": "demo@example.com", "password": "demo-password-change-me"},
    )
    ok = client.get("/metrics/demo", headers={"X-Workspace-Id": str(demo_user["workspace"].id)})
    assert ok.status_code == 200
    assert ok.json()["total_views"] == 64800

    denied = client.get("/metrics/demo", headers={"X-Workspace-Id": str(demo_user["other"].id)})
    # user is not a member of other workspace
    assert denied.status_code == 403
