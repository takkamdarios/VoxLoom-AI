def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["app"] == "VoxLoom AI"
    assert data["external_writes_enabled"] is False
    assert data["version"] == "0.2.0"
    assert data["api_contract_version"] == "2026-12-20-ayrshare"
    assert data["build_revision"]


def test_ready_dev_redis_degraded_ok(client, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "_check_postgres", lambda: "ok")
    monkeypatch.setattr(main, "_check_redis", lambda: "unavailable")
    res = client.get("/ready")
    assert res.status_code == 200
    assert res.json() == {"status": "ready", "checks": {"postgres": "ok", "redis": "degraded"}}


def test_ready_postgres_down_is_503(client, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "_check_postgres", lambda: "unavailable")
    monkeypatch.setattr(main, "_check_redis", lambda: "ok")
    res = client.get("/ready")
    assert res.status_code == 503
    assert res.json()["status"] == "not_ready"


def test_ready_production_requires_redis(client, monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "_check_postgres", lambda: "ok")
    monkeypatch.setattr(main, "_check_redis", lambda: "unavailable")
    monkeypatch.setattr(main.settings, "app_env", "production")
    res = client.get("/ready")
    assert res.status_code == 503
    assert res.json()["checks"]["redis"] == "unavailable"
