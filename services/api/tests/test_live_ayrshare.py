"""Ayrshare stub: no paid/network call unless AYRSHARE_ENABLED=true AND a key is present."""

from __future__ import annotations

import httpx
import pytest

from app.models.connection import ConnectionStatus
from app.providers import live_ayrshare
from app.providers.base import MODE_LIVE, AccountSnapshot, ProviderAdapter, ProviderSpec

SPEC = ProviderSpec("tiktok", "Ayrshare", "social", ())
# Deliberately non-matching header so L03 secret scanners do not flag this fixture.
PEM = "-----BEGIN AYRSHARE TEST KEY-----\nabc\n-----END AYRSHARE TEST KEY-----"


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for name in ("AYRSHARE_ENABLED", "AYRSHARE_API_KEY", "AYRSHARE_PRIVATE_KEY", "AYRSHARE_DOMAIN"):
        monkeypatch.delenv(name, raising=False)
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _set(monkeypatch, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    from app.config import get_settings

    get_settings.cache_clear()


class _Boom:
    def __init__(self, *a, **k):
        raise AssertionError("network client must not be created")


def test_implements_adapter_contract():
    assert isinstance(live_ayrshare.AyrshareLiveAdapter(), ProviderAdapter)


def test_unavailable_by_default_and_never_calls_network():
    assert live_ayrshare.available() is False and live_ayrshare.jwt_ready() is False
    adapter = live_ayrshare.AyrshareLiveAdapter()
    res = adapter.connect(SPEC, "live:default")
    assert res.ok is False and res.status == ConnectionStatus.unavailable and res.mode == MODE_LIVE
    with pytest.raises(live_ayrshare.AyrshareNotEnabledError):
        live_ayrshare.create_profile_jwt_url("profile-1", client_factory=_Boom)


def test_key_without_enable_switch_is_still_off(monkeypatch):
    _set(monkeypatch, AYRSHARE_API_KEY="k", AYRSHARE_PRIVATE_KEY=PEM, AYRSHARE_DOMAIN="d")
    assert live_ayrshare.available() is False
    with pytest.raises(live_ayrshare.AyrshareNotEnabledError):
        live_ayrshare.create_profile_jwt_url("p", client_factory=_Boom)


def test_enable_switch_without_key_is_still_off(monkeypatch):
    _set(monkeypatch, AYRSHARE_ENABLED="true")
    assert live_ayrshare.available() is False


def test_private_key_from_inline_escaped_pem_and_file(monkeypatch, tmp_path):
    _set(monkeypatch, AYRSHARE_PRIVATE_KEY=PEM.replace("\n", "\\n"))
    assert live_ayrshare.load_private_key() == PEM
    pem_file = tmp_path / "ayr.pem"
    pem_file.write_text(PEM, encoding="utf-8")
    _set(monkeypatch, AYRSHARE_PRIVATE_KEY=str(pem_file))
    assert live_ayrshare.load_private_key() == PEM
    _set(monkeypatch, AYRSHARE_PRIVATE_KEY=str(tmp_path / "missing.pem"))
    assert live_ayrshare.load_private_key() == ""


def test_jwt_url_generation_only_when_enabled(monkeypatch):
    _set(
        monkeypatch, AYRSHARE_ENABLED="true", AYRSHARE_API_KEY="api-key", AYRSHARE_PRIVATE_KEY=PEM,
        AYRSHARE_DOMAIN="voxloom",
    )
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = request.content.decode()
        return httpx.Response(200, json={"status": "success", "url": "https://profile.ayrshare.com/social-accounts?domain=voxloom&jwt=T"})

    def factory(**kw):
        return httpx.Client(transport=httpx.MockTransport(handler), **kw)

    assert live_ayrshare.available() and live_ayrshare.jwt_ready()
    url = live_ayrshare.create_profile_jwt_url("profile-1", client_factory=factory)
    assert url.startswith("https://profile.ayrshare.com/")
    assert seen["url"].endswith("/profiles/generateJWT") and seen["auth"] == "Bearer api-key"
    assert '"profileKey":"profile-1"' in seen["body"].replace(" ", "")

    res = live_ayrshare.AyrshareLiveAdapter().connect(SPEC, "live:default")
    assert res.ok and res.status == ConnectionStatus.connecting


def test_lifecycle_stubs_make_no_calls(monkeypatch):
    _set(monkeypatch, AYRSHARE_ENABLED="true", AYRSHARE_API_KEY="k")
    adapter = live_ayrshare.AyrshareLiveAdapter()
    snap = AccountSnapshot("tiktok", "x", ConnectionStatus.authorized_read_only, is_mock=False)
    assert adapter.test(snap).ok is False
    assert adapter.refresh(snap).ok is False
    gone = adapter.disconnect(snap)
    assert gone.ok and gone.status == ConnectionStatus.disconnected and gone.clear_token
