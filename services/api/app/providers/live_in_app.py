"""Live In-app notification adapter.

No external OAuth. Connecting enables workspace alerts delivery through the product itself.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec


def _now() -> datetime:
    return datetime.now(UTC)


class InAppLiveAdapter:
    mode = MODE_LIVE

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del simulate  # live path rejects simulate upstream
        return AdapterResult(
            ok=True,
            status=S.verified_write,
            mode=self.mode,
            message="In-app notifications connected. Alerts will deliver inside VoxLoom.",
            capabilities=tuple(spec.mock_capabilities),
            verified=True,
            transitions=(S.connecting.value, S.verified_write.value),
            metadata={"channel": "in_app"},
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        if snapshot.status not in (S.authorized_read_only, S.verified_write):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message=f"Account is {snapshot.status.value}; reconnect to retry.",
                last_error=snapshot.last_error, transitions=(snapshot.status.value,),
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode,
            message="In-app channel healthy.",
            capabilities=snapshot.capabilities, verified=True,
            transitions=(snapshot.status.value,),
            metadata={"health_category": "ok", "checked_at": _now().isoformat()},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        if snapshot.status not in (S.authorized_read_only, S.verified_write):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message=f"Cannot refresh an account that is {snapshot.status.value}.",
                transitions=(snapshot.status.value,),
            )
        return AdapterResult(
            ok=True, status=S.verified_write, mode=self.mode,
            message="In-app channel refreshed.",
            capabilities=snapshot.capabilities, verified=True,
            transitions=(snapshot.status.value,),
        )

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="Disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )
