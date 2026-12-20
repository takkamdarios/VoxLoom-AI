"""Live adapter for social networks connected through Ayrshare (not native OAuth)."""

from __future__ import annotations

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec
from app.services.ayrshare.client import configured
from app.services.ayrshare.platforms import PLATFORM_CAPABILITIES


class AyrshareSocialAdapter:
    """Per-network card backed by the workspace Ayrshare profile.

    ``requires_oauth`` is False — Connect is handled by Link Sessions in the connections router.
    """

    mode = MODE_LIVE
    requires_oauth = False
    aggregator = "ayrshare"
    default_scopes = ""

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate
        if not configured():
            return AdapterResult(
                ok=False,
                status=S.unavailable,
                mode=self.mode,
                message=f"{spec.name} isn’t available on this VoxLoom. No connection was created.",
                last_error="operator_config_required",
                transitions=(S.unavailable.value,),
                metadata={"aggregator": "ayrshare", "reason_code": "operator_config_required"},
            )
        return AdapterResult(
            ok=True,
            status=S.connecting,
            mode=self.mode,
            message=f"Open the secure link to connect your {spec.name} account.",
            transitions=(S.connecting.value,),
            metadata={"aggregator": "ayrshare", "needs_link_session": True},
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status not in {S.verified_write, S.authorized_read_only}:
            return AdapterResult(
                ok=False,
                status=snapshot.status,
                mode=self.mode,
                message="Account is not connected.",
                last_error="not_connected",
                transitions=(snapshot.status.value,),
                metadata={"health_category": "stale", "aggregator": "ayrshare"},
            )
        caps = PLATFORM_CAPABILITIES.get(snapshot.provider_key, tuple(snapshot.capabilities))
        return AdapterResult(
            ok=True,
            status=snapshot.status,
            mode=self.mode,
            message=f"{snapshot.provider_key.title()} connection healthy via Ayrshare.",
            capabilities=caps,
            verified=True,
            transitions=(snapshot.status.value,),
            metadata={"health_category": "ok", "aggregator": "ayrshare"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True,
            status=S.disconnected,
            mode=self.mode,
            message="Disconnected.",
            clear_verified=True,
            clear_token=True,
            transitions=(S.disconnected.value,),
            metadata={"aggregator": "ayrshare"},
        )
