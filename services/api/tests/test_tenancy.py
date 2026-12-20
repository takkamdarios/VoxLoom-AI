import uuid

from app.models.user import Membership, Role, User, Workspace
from app.security import hash_password


def test_cross_tenant_denied(client, demo_user, db_session):
    outsider = User(
        id=uuid.uuid4(),
        email="outsider@example.com",
        password_hash=hash_password("outsider-password"),
        display_name="Outsider",
    )
    outsider_ws = Workspace(
        id=uuid.uuid4(),
        name="Outsider WS",
        slug="outsider",
        timezone="Europe/Brussels",
        is_demo=False,
    )
    db_session.add_all([outsider, outsider_ws])
    db_session.flush()
    db_session.add(
        Membership(id=uuid.uuid4(), workspace_id=outsider_ws.id, user_id=outsider.id, role=Role.owner)
    )
    db_session.commit()

    client.post("/auth/login", json={"email": "outsider@example.com", "password": "outsider-password"})
    res = client.get("/agents", headers={"X-Workspace-Id": str(demo_user["workspace"].id)})
    assert res.status_code == 403
