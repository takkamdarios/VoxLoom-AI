"""API contracts the War Room / Connections UI depends on, plus provider-contract and cleanup-script checks.

These complement tests/test_qa_matrix.py (which owns the A01–L10 scenario IDs, so nothing here uses an ID-shaped
name). Browser-only checks (widths, keyboard, contrast, reduced motion) cannot run without Playwright: apps/web has no
Playwright dependency or config, so those are registered as SKIPPED with a reason rather than faked.

Tests under "defect probes" assert behaviour that is plainly expected but that the current implementation may not
satisfy. They are intentionally NOT xfail/weakened: a red result there is a real finding (see docs/QA_EVIDENCE.md).
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from passlib.context import CryptContext

from app.main import app
from app.models.agent import AgentDefinition, AgentTask
from app.models.connection import ConnectionAccount
from app.models.conversation import Conversation, Message
from app.models.user import Membership, Role, User, Workspace
from app.providers import PROVIDERS
from app.scripts import qa_purge, qa_seed
from app.scripts.qa_verify_clean import verify_clean
from app.security import create_session

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = API_ROOT.parents[1]
WEB = REPO_ROOT / "apps" / "web"
_FAST = CryptContext(schemes=["bcrypt"], bcrypt__rounds=4)


# ------------------------------------------------------------------------------------------------------ helpers
def _mk(db, ws_name: str, role: Role = Role.owner):
    ws = Workspace(id=uuid.uuid4(), name=ws_name, slug=f"{ws_name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:6]}",
                   timezone="Europe/Brussels", is_demo=False)
    user = User(id=uuid.uuid4(), email=f"u{uuid.uuid4().hex[:8]}@qa-ui.example.com", password_hash=_FAST.hash("x" * 10),
                display_name="UI Contract")
    db.add_all([ws, user])
    db.flush()
    db.add(Membership(id=uuid.uuid4(), workspace_id=ws.id, user_id=user.id, role=role))
    db.commit()
    return ws, user


@pytest.fixture(autouse=True)
def _no_live_credentials(monkeypatch):
    for spec in PROVIDERS:
        for name in spec.live_env:
            monkeypatch.delenv(name, raising=False)


@pytest.fixture()
def ui(client, db_session):
    ws, user = _mk(db_session, "UI Contract")
    client.cookies.clear()
    raw, _ = create_session(db_session, user)
    client.cookies.set("voxloom_session", raw)
    return SimpleNamespace(c=client, db=db_session, ws=ws, user=user, h={"X-Workspace-Id": str(ws.id)})


def _ts_interface(name: str) -> tuple[set[str], set[str]]:
    """(required, all) field names of `export interface <name>` in apps/web/src/lib/types.ts (resolves `extends`)."""
    text = (WEB / "src" / "lib" / "types.ts").read_text(encoding="utf-8")
    m = re.search(rf"export interface {name}(?: extends (\w+))? \{{(.*?)\n\}}", text, re.S)
    assert m, f"interface {name} not found in types.ts"
    required: set[str] = set()
    allf: set[str] = set()
    if m.group(1):
        required, allf = _ts_interface(m.group(1))
    for line in m.group(2).splitlines():
        fm = re.match(r"\s{2}(\w+)(\?)?:", line)
        if fm:
            allf.add(fm.group(1))
            if not fm.group(2):
                required.add(fm.group(1))
    return required, allf


def _norm(path: str) -> str:
    return re.sub(r"\$\{[^}]*\}|\{[^}]*\}", "{}", path.split("?")[0]).rstrip("/") or "/"


# -------------------------------------------------------------------------------------- UI -> API path contract
def test_ui_contract_every_path_called_by_web_exists_in_openapi():
    src = (WEB / "src" / "lib" / "api.ts").read_text(encoding="utf-8")
    used = set()
    for m in re.finditer(
        r"[`\"'](/(?:auth|workspaces|overview|agents|brand|connections|loomcircle|war-room|metrics|health|notifications)[^`\"']*)[`\"']",
        src,
    ):
        used.add(_norm(m.group(1)))
    assert len(used) >= 20, used  # sanity: the regex found the real call sites
    served = {_norm(p) for p in app.openapi()["paths"]}
    missing = sorted(used - served)
    assert missing == [], f"web calls routes the API does not serve: {missing}"
    for p in (
        "/loomcircle/conversations",
        "/loomcircle/conversations/{}",
        "/loomcircle/conversations/{}/messages",
        "/loomcircle/conversations/{}/events",
        "/connections",
        "/connections/{}/connect",
        "/connections/sessions/{}",
        "/connections/{}/link-session",
        "/connections/{}/test",
        "/connections/{}/refresh",
        "/connections/{}/disconnect",
        "/connections/{}/verify",
        "/connections/{}/sync",
        "/connections/{}/reconnect",
        "/brand/vocabulary/check",
        "/overview",
    ):
        assert p in used and p in served, p


def test_ui_contract_response_shapes_cover_typescript_required_fields(ui):
    c, h = ui.c, ui.h
    conv = c.post("/war-room/conversations", json={"title": "Shape", "kind": "war_room"}, headers=h).json()
    posted = c.post(f"/war-room/conversations/{conv['id']}/messages", json={"body": "@radar hi"}, headers=h).json()
    conn = c.post("/connections/tiktok/connect", json={"mode": "mock"}, headers=h).json()
    samples = {
        "Conversation": conv,
        "WarRoomMessage": posted["message"],
        "Agent": c.get("/agents/radar", headers=h).json(),
        "AgentTask": c.get("/agents/radar/tasks", headers=h).json()[0],
        "Connection": conn["connection"],
        "ConnectionAction": conn,
        "Overview": c.get("/overview", headers=h).json(),
    }
    for name, payload in samples.items():
        required, declared = _ts_interface(name)
        missing = required - set(payload)
        assert not missing, f"{name}: API payload lacks fields the UI requires: {sorted(missing)}"
    # optional-in-TS fields are all actually delivered by this backend (the UI no longer has to guess)
    for name in ("Conversation", "WarRoomMessage"):
        _, declared = _ts_interface(name)
        assert declared <= set(samples[name]) | {"updated_at"}, (name, sorted(declared - set(samples[name])))
    followup = posted["followups"][0]
    assert set(followup) == set(posted["message"])


def test_ui_contract_post_message_returns_message_and_followups(ui):
    conv = ui.c.post("/war-room/conversations", json={"title": "P", "kind": "war_room"}, headers=ui.h).json()
    res = ui.c.post(f"/war-room/conversations/{conv['id']}/messages", json={"body": "plain"}, headers=ui.h).json()
    assert set(res) == {"message", "followups"} and res["followups"] == []
    assert isinstance(res["message"]["mentions"], list) and res["message"]["task_event"] is None
    web = (WEB / "src" / "lib" / "api.ts").read_text(encoding="utf-8")
    assert "normalizePostMessage" in web and "followups" in web


def test_ui_contract_sse_payload_equals_rest_message_shape(ui):
    conv = ui.c.post("/war-room/conversations", json={"title": "S", "kind": "war_room"}, headers=ui.h).json()
    ui.c.post(f"/war-room/conversations/{conv['id']}/messages", json={"body": "@atlas go"}, headers=ui.h)
    rest = ui.c.get(f"/war-room/conversations/{conv['id']}/messages", headers=ui.h).json()
    got = []
    with ui.c.stream("GET", f"/war-room/conversations/{conv['id']}/events?after_sequence=0", headers=ui.h) as res:
        buf = ""
        for chunk in res.iter_text():
            buf += chunk
            if "event: heartbeat" in buf:
                break
    for block in buf.split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        if fields.get("event") == "message":
            got.append(json.loads(fields["data"]))
    assert got == json.loads(json.dumps(rest))  # same keys/values/order as the REST list
    api_ts = (WEB / "src" / "lib" / "api.ts").read_text(encoding="utf-8")
    assert "/events?after_sequence=" in api_ts


def test_ui_contract_vitest_suite_for_war_room_is_present():
    stub = WEB / "src" / "components" / "war-room" / "war-room.test.tsx"
    assert stub.exists()
    text = stub.read_text(encoding="utf-8")
    for needle in ("safe markdown", "mention autocomplete", "normalizePostMessage", "mergeMessages"):
        assert needle in text, needle
    pkg = json.loads((WEB / "package.json").read_text(encoding="utf-8"))
    assert pkg["scripts"]["test"] == "vitest run" and "vitest" in pkg["devDependencies"]


_PLAYWRIGHT = "playwright" in json.dumps(json.loads((WEB / "package.json").read_text(encoding="utf-8")))


@pytest.mark.skipif(
    True,
    reason=(
        "NOT_IMPLEMENTED: Playwright is not installed in apps/web (no @playwright/test dependency, no playwright.config)"
        if not _PLAYWRIGHT else "NOT_IMPLEMENTED: Playwright is installed but no responsive E2E spec is authored"
    ),
)
@pytest.mark.parametrize("width", [375, 768, 1024, 1440, 1920])
def test_ui_browser_responsive_width_no_horizontal_overflow(width):
    raise AssertionError("browser test placeholder — must never be reported as passed")


# ------------------------------------------------------------------------- per-provider contract (all 12 providers)
@pytest.mark.parametrize("spec", PROVIDERS, ids=[p.key for p in PROVIDERS])
def test_provider_contract_mock_lifecycle_and_live_blocker(ui, spec, monkeypatch):
    """Per-provider coverage: mock lifecycle is TESTED_MOCK and never live; live is BLOCKED_EXTERNAL/501 — never success."""
    c, h = ui.c, ui.h
    row = next(i for i in c.get("/connections", headers=h).json() if i["provider_key"] == spec.key)
    assert (row["id"], row["status"], row["group"], row["name"]) == (None, "disconnected", spec.group, spec.name)

    res = c.post(f"/connections/{spec.key}/connect", json={"mode": "mock"}, headers=h).json()
    conn = res["connection"]
    assert res["ok"] is True and res["mode"] == "TESTED_MOCK" and res["transitions"] == ["connecting", "mock_authorized"]
    assert (conn["status"], conn["is_mock"], conn["live_usable"], conn["mode"]) == ("mock_authorized", True, False, "TESTED_MOCK")
    assert set(conn["capabilities"]) == set(spec.mock_capabilities)
    for action in ("test", "refresh"):
        out = c.post(f"/connections/{conn['id']}/{action}", headers=h).json()
        assert out["ok"] is True and out["connection"]["live_usable"] is False and "TEST ONLY" in out["message"]
    gone = c.post(f"/connections/{conn['id']}/disconnect", headers=h).json()["connection"]
    assert (gone["status"], gone["has_token_ref"], gone["capabilities"]) == ("disconnected", False, [])
    before = ui.db.query(ConnectionAccount).count()

    live = c.post(f"/connections/{spec.key}/connect", json={"mode": "live"}, headers=h)
    if spec.key == "in_app":
        # In-app completes without external OAuth apps.
        assert live.status_code == 200
        body = live.json()
        assert body["ok"] is True and body["mode"] == "LIVE"
        assert body["connection"]["status"] == "verified_write"
        assert body["connection"]["is_mock"] is False and body["connection"]["live_usable"] is True
        cid = body["connection"]["id"]
        assert c.post(f"/connections/{cid}/test", headers=h).json()["ok"] is True
        assert c.post(f"/connections/{cid}/disconnect", headers=h).json()["connection"]["status"] == "disconnected"
    elif spec.key in {"tiktok", "instagram", "facebook", "youtube"}:
        assert live.status_code == 503 and live.json()["detail"]["code"] == "BLOCKED_EXTERNAL"
        secret_canary = f"qa-canary-{uuid.uuid4().hex}"
        monkeypatch.setenv("AYRSHARE_API_KEY", secret_canary)
        from app.config import get_settings
        from unittest.mock import MagicMock, patch

        get_settings.cache_clear()
        fake = MagicMock()
        fake.id = uuid.uuid4()
        fake.session_url = "https://profile.ayrshare.com/?session=ayr_ls_ui"
        with patch("app.routers.connections.start_link_session", return_value=fake):
            live = c.post(f"/connections/{spec.key}/connect", json={"mode": "live"}, headers=h)
        assert live.status_code == 200, live.text
        body = live.json()
        assert body["authorization_url"] and body["connection"]["status"] == "connecting"
        assert body["connection"]["live_usable"] is False
        assert body["link_session_id"] == str(fake.id)
        assert secret_canary not in live.text and secret_canary not in (body.get("authorization_url") or "")
        c.post(f"/connections/{body['connection']['id']}/disconnect", headers=h)
        get_settings.cache_clear()
    elif spec.key == "chatgpt":
        assert live.status_code == 503 and live.json()["detail"]["code"] == "BLOCKED_EXTERNAL"
        for name in spec.live_env:
            monkeypatch.setenv(name, f"qa-canary-{uuid.uuid4().hex}")
        live = c.post(f"/connections/{spec.key}/connect", json={"mode": "live"}, headers=h)
        assert live.status_code == 200
        body = live.json()
        assert body["ok"] is False and body["connection"]["status"] == "unavailable"
        assert body["connection"]["live_usable"] is False
        assert "qa-canary-" not in live.text
        c.post(f"/connections/{body['connection']['id']}/disconnect", headers=h)
    elif spec.key in {"openai", "local_ai", "runway", "ffmpeg", "whatsapp", "email"}:
        assert live.status_code == 503 and live.json()["detail"]["code"] == "BLOCKED_EXTERNAL"
        for name in spec.live_env:
            monkeypatch.setenv(name, f"qa-canary-{uuid.uuid4().hex}")
        if spec.key == "openai":
            monkeypatch.setattr(
                "app.providers.live_openai.verify_api_key",
                lambda: (False, "OpenAI rejected the API key.", "auth_failure"),
            )
        elif spec.key == "local_ai":
            monkeypatch.setenv("LOCAL_AI_BASE_URL", "http://127.0.0.1:9")
            monkeypatch.setattr(
                "app.providers.live_tools.LocalAILiveAdapter._probe",
                lambda self, base: (False, "Local AI unreachable.", "network"),
            )
        elif spec.key == "runway":
            monkeypatch.setattr(
                "app.providers.live_tools.RunwayLiveAdapter._verify",
                lambda self: (False, "Runway rejected the API key.", "auth_failure"),
            )
        elif spec.key == "ffmpeg":
            monkeypatch.setattr(
                "app.providers.live_tools.FFmpegLiveAdapter._verify",
                lambda self: (False, "FFmpeg binary not found.", "auth_failure", None),
            )
        elif spec.key == "whatsapp":
            monkeypatch.setattr(
                "app.providers.live_tools.WhatsAppLiveAdapter._verify",
                lambda self: (False, "WhatsApp rejected the access token.", "auth_failure"),
            )
        elif spec.key == "email":
            monkeypatch.setattr(
                "app.providers.live_tools.EmailLiveAdapter._verify",
                lambda self: (False, "SMTP authentication failed.", "auth_failure"),
            )
        live = c.post(f"/connections/{spec.key}/connect", json={"mode": "live"}, headers=h)
        assert live.status_code == 200, live.text
        body = live.json()
        assert body["ok"] is False and body["connection"]["live_usable"] is False
        assert "qa-canary-" not in live.text
        c.post(f"/connections/{body['connection']['id']}/disconnect", headers=h)
    else:
        raise AssertionError(f"unhandled provider in contract: {spec.key}")
    assert c.post(f"/connections/{spec.key}/connect", json={"mode": "live", "simulate": "failed"}, headers=h).status_code == 422


# ------------------------------------------------------------------------------------ qa_verify_clean.py checks
def test_verify_clean_reports_clean_db_with_35_agents(db_session):
    report = verify_clean(db_session)
    assert report["ok"] is True and report["agents_present"] == 35 and report["problems"] == []
    assert set(report["residual"].values()) == {0}


def test_verify_clean_detects_each_kind_of_residue_and_scopes_by_run(db_session, monkeypatch):
    monkeypatch.setattr(qa_seed, "hash_password", _FAST.hash)
    qa_seed.seed_qa(db_session, "qa_ver_one")
    db_session.commit()
    full = verify_clean(db_session)
    assert full["ok"] is False
    assert all(full["residual"][k] > 0 for k in ("messages", "conversations", "tasks", "connections"))
    assert any("messages still carry qa_run_id" in p for p in full["problems"])
    assert verify_clean(db_session, "qa_ver_one")["ok"] is False
    other = verify_clean(db_session, "qa_ver_two")  # a different run id has no residue
    assert other["ok"] is True and set(other["residual"].values()) == {0}

    plan = qa_purge.plan_purge(db_session, "qa_ver_one")
    qa_purge.execute_purge(db_session, plan)
    db_session.commit()
    assert verify_clean(db_session)["ok"] is True


def test_verify_clean_fails_when_agent_roster_is_not_35(db_session):
    db_session.delete(db_session.query(AgentDefinition).filter_by(agent_key="partner").one())
    db_session.commit()
    report = verify_clean(db_session)
    assert report["ok"] is False and report["agents_present"] == 34
    assert any("agent roster has 34 rows, expected 35" in p for p in report["problems"])


# ----------------------------------------------------------------------------------------------- defect probes
def test_probe_email_address_is_not_an_agent_mention(ui):
    """'ping me at jo@radar.com' contains an e-mail, not a mention. The web helper ignores e-mails; the server must agree."""
    conv = ui.c.post("/war-room/conversations", json={"title": "Email", "kind": "war_room"}, headers=ui.h).json()
    out = ui.c.post(f"/war-room/conversations/{conv['id']}/messages", json={"body": "ping me at jo@radar.com"}, headers=ui.h).json()
    assert out["message"]["mentions"] == []
    assert out["followups"] == []
    assert ui.db.query(AgentTask).filter_by(workspace_id=ui.ws.id).count() == 0


def test_probe_idempotent_retry_returns_only_its_own_followups(ui):
    """Retrying message #1 must return #1's acks only — not acks that belong to later messages in the room."""
    conv = ui.c.post("/war-room/conversations", json={"title": "Retry scope", "kind": "war_room"}, headers=ui.h).json()
    url = f"/war-room/conversations/{conv['id']}/messages"
    first = ui.c.post(url, json={"body": "@radar first", "client_message_id": "m-1"}, headers=ui.h).json()
    ui.c.post(url, json={"body": "@atlas second"}, headers=ui.h)
    retry = ui.c.post(url, json={"body": "@radar first", "client_message_id": "m-1"}, headers=ui.h).json()
    assert retry["message"]["id"] == first["message"]["id"]
    assert [f["id"] for f in retry["followups"]] == [f["id"] for f in first["followups"]]


def test_probe_qa_manifest_dir_is_repo_docs_qa_manifests():
    """The seed/purge docstrings and the QA brief put manifests in <repo>/docs/qa_manifests, not services/docs."""
    expected = REPO_ROOT / "docs" / "qa_manifests"
    assert qa_seed.MANIFEST_DIR == expected and qa_purge.MANIFEST_DIR == expected


def test_probe_purge_of_one_run_keeps_disabled_agent_marker_for_other_active_run(db_session, monkeypatch):
    """Run B's 'Partner Blocked' fixtures rely on the partner agent being disabled; purging run A must not silently re-enable it."""
    monkeypatch.setattr(qa_seed, "hash_password", _FAST.hash)
    for run in ("qa_probe_a", "qa_probe_b"):
        qa_seed.seed_qa(db_session, run)
        db_session.commit()
    qa_purge.execute_purge(db_session, qa_purge.plan_purge(db_session, "qa_probe_a"))
    db_session.commit()
    assert db_session.query(Conversation).filter_by(qa_run_id="qa_probe_b", title="TEST Partner Blocked").count() == 1
    partner = db_session.query(AgentDefinition).filter_by(agent_key="partner").one()
    assert "__disabled__" in partner.allowed_tools
