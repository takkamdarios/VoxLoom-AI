def test_update_locale(client, demo_user):
    login = client.post(
        "/auth/login",
        json={"email": "demo@example.com", "password": "demo-password-change-me"},
    )
    assert login.status_code == 200

    fr = client.patch("/auth/me/locale", json={"locale": "fr"})
    assert fr.status_code == 200
    assert fr.json()["locale"] == "fr"

    me = client.get("/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["locale"] == "fr"

    bad = client.patch("/auth/me/locale", json={"locale": "de"})
    assert bad.status_code == 422
