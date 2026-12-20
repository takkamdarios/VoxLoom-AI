"""Mock provider adapter: simulates the connection lifecycle with NO external calls.

Every result is labelled ``TESTED_MOCK`` and a successful mock connect lands in ``mock_authorized`` —
never ``authorized_read_only`` or ``verified_write``, which are reserved for real, verified connectors.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_MOCK, AccountSnapshot, AdapterResult, ProviderSpec

MOCK_TOKEN_TTL = timedelta(days=30)
SIMULATIONS = ("failed", "needs_permission", "expired", "revoked")


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _mock_token_ref() -> str:
    return f"enc:mock:{uuid.uuid4().hex[:8]}"


class MockProviderAdapter:
    mode = MODE_MOCK

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        now = _now()
        if simulate == "failed":
            return AdapterResult(
                ok=False, status=S.failed, mode=self.mode,
                message="Simulated authorization failure (mock).",
                last_error="Simulated authorization failure (mock). No external call was made.",
                transitions=(S.connecting.value, S.failed.value),
            )
        if simulate == "needs_permission":
            return AdapterResult(
                ok=False, status=S.needs_permission, mode=self.mode,
                message="Simulated missing permission scope (mock).",
                last_error="Simulated: required permission scopes were not granted (mock).",
                transitions=(S.connecting.value, S.needs_permission.value),
            )
        if simulate == "expired":
            return AdapterResult(
                ok=False, status=S.expired, mode=self.mode,
                message="Simulated expired authorization (mock).",
                last_error="Simulated: authorization expired (mock).",
                expires_at=now - timedelta(minutes=1),
                encrypted_token_ref=_mock_token_ref(),
                transitions=(S.connecting.value, S.expired.value),
            )
        if simulate == "revoked":
            return AdapterResult(
                ok=False, status=S.revoked, mode=self.mode,
                message="Simulated revoked authorization (mock).",
                last_error="Simulated: access was revoked by the account owner (mock).",
                transitions=(S.connecting.value, S.revoked.value),
            )
        return AdapterResult(
            ok=True, status=S.mock_authorized, mode=self.mode,
            message="Mock authorization simulated. TEST ONLY — no real account is linked.",
            capabilities=tuple(spec.mock_capabilities),
            expires_at=now + MOCK_TOKEN_TTL,
            encrypted_token_ref=_mock_token_ref(),
            verified=True,
            transitions=(S.connecting.value, S.mock_authorized.value),
            metadata={"simulated": True},
        )

    def _keep(self, snap: AccountSnapshot, *, ok: bool, message: str, error: str | None = None) -> AdapterResult:
        """Result that leaves the account state untouched."""
        return AdapterResult(
            ok=ok, status=snap.status, mode=self.mode, message=message,
            capabilities=snap.capabilities, last_error=error if error is not None else snap.last_error,
            expires_at=snap.expires_at, transitions=(snap.status.value,),
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        now = _now()
        status = snapshot.status
        if status in (S.disconnected, S.connecting):
            return self._keep(snapshot, ok=False, message="Not connected; nothing to test.",
                              error="Not connected.")
        if status == S.revoked or simulate == "revoked":
            return AdapterResult(
                ok=False, status=S.revoked, mode=self.mode, message="Authorization was revoked (mock).",
                last_error="Access revoked. Reconnect required.", clear_token=True,
                transitions=(S.revoked.value,),
            )
        expires = _aware(snapshot.expires_at)
        if status == S.expired or simulate == "expired" or (expires is not None and expires <= now):
            return AdapterResult(
                ok=False, status=S.expired, mode=self.mode, message="Authorization expired (mock). Refresh required.",
                last_error="Authorization expired.", expires_at=snapshot.expires_at,
                transitions=(S.expired.value,),
            )
        if simulate == "failed":
            return AdapterResult(
                ok=False, status=S.failed, mode=self.mode, message="Simulated test failure (mock).",
                last_error="Simulated provider test failure (mock). No external call was made.",
                expires_at=snapshot.expires_at, transitions=(S.failed.value,),
            )
        if simulate == "needs_permission":
            return AdapterResult(
                ok=False, status=S.needs_permission, mode=self.mode,
                message="Simulated missing permission scope (mock).",
                last_error="Simulated: required permission scopes are missing (mock).",
                expires_at=snapshot.expires_at, transitions=(S.needs_permission.value,),
            )
        if status in (S.failed, S.needs_permission, S.unavailable):
            return self._keep(snapshot, ok=False, message=f"Account is {status.value}; reconnect to retry.")
        # mock_authorized (the only healthy mock state): verified in simulation only.
        return AdapterResult(
            ok=True, status=S.mock_authorized, mode=self.mode,
            message="Mock test passed. TEST ONLY — not a verified production connection.",
            capabilities=snapshot.capabilities, expires_at=snapshot.expires_at, verified=True,
            transitions=(S.mock_authorized.value,),
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        status = snapshot.status
        if status == S.revoked:
            return self._keep(snapshot, ok=False, message="Revoked access cannot be refreshed; reconnect.",
                              error="Access revoked. Reconnect required.")
        if status not in (S.mock_authorized, S.expired):
            return self._keep(snapshot, ok=False, message=f"Cannot refresh an account that is {status.value}.")
        caps = snapshot.capabilities
        return AdapterResult(
            ok=True, status=S.mock_authorized, mode=self.mode,
            message="Mock token refresh simulated. TEST ONLY.",
            capabilities=caps, expires_at=_now() + MOCK_TOKEN_TTL,
            encrypted_token_ref=_mock_token_ref(), verified=True,
            transitions=(S.connecting.value, S.mock_authorized.value) if status == S.expired
            else (S.mock_authorized.value,),
        )

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="Disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )
