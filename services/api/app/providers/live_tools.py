"""Live adapters for API-key / local tooling providers (no OAuth redirect)."""

from __future__ import annotations

import os
import shutil
import smtplib
import socket
from datetime import UTC, datetime
from urllib.parse import urlparse

import httpx

from app.models.connection import ConnectionStatus as S
from app.providers.base import MODE_LIVE, AccountSnapshot, AdapterResult, ProviderSpec

HTTP_TIMEOUT = httpx.Timeout(15.0, connect=8.0)


def _env(*names: str) -> str:
    from app.services.provider_creds import get_cred

    for name in names:
        value = get_cred(name)
        if value:
            return value
    return ""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _fail(message: str, category: str = "network") -> AdapterResult:
    return AdapterResult(
        ok=False, status=S.failed, mode=MODE_LIVE, message=message, last_error=message,
        transitions=(S.connecting.value, S.failed.value),
        metadata={"health_category": category},
    )


def _ok(spec: ProviderSpec, message: str, *, token_ref: str | None = None, caps: tuple[str, ...] | None = None) -> AdapterResult:
    return AdapterResult(
        ok=True, status=S.verified_write, mode=MODE_LIVE, message=message,
        capabilities=caps or tuple(spec.mock_capabilities),
        verified=True, encrypted_token_ref=token_ref,
        transitions=(S.connecting.value, S.verified_write.value),
        metadata={"checked_at": _now()},
    )


def _ssrf_blocked(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return True
    if not host:
        return True
    blocked = {"169.254.169.254", "metadata.google.internal", "metadata"}
    if host in blocked or host.endswith(".internal"):
        return True
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = info[4][0]
        if ip.startswith("169.254."):
            return True
    return False


class LocalAILiveAdapter:
    mode = MODE_LIVE
    requires_oauth = False

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate
        base = _env("LOCAL_AI_BASE_URL").rstrip("/")
        if not base:
            return _fail("LOCAL_AI_BASE_URL is not configured.", "auth_failure")
        if _ssrf_blocked(base):
            return _fail("LOCAL_AI_BASE_URL is not allowed (SSRF protection).", "auth_failure")
        ok, message, category = self._probe(base)
        if not ok:
            return _fail(message, category)
        return _ok(spec, message, token_ref="enc:env:LOCAL_AI_BASE_URL")

    def _probe(self, base: str) -> tuple[bool, str, str]:
        candidates = [f"{base}/models", f"{base}/v1/models", f"{base}/health", base]
        last_err = "Local AI endpoint unreachable."
        category = "network"
        for url in candidates:
            try:
                with httpx.Client(timeout=HTTP_TIMEOUT, follow_redirects=False) as client:
                    res = client.get(url)
            except httpx.TimeoutException:
                return False, "Local AI request timed out.", "timeout"
            except httpx.HTTPError as exc:
                last_err = f"Local AI network error: {exc.__class__.__name__}"
                continue
            if res.status_code < 500:
                return True, f"Local AI reachable at {urlparse(base).netloc or base}.", "ok"
            last_err = f"Local AI returned HTTP {res.status_code}."
            category = "network"
        return False, last_err, category

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        base = _env("LOCAL_AI_BASE_URL").rstrip("/")
        ok, message, category = self._probe(base) if base and not _ssrf_blocked(base) else (False, "Not configured.", "auth_failure")
        if not ok:
            return AdapterResult(
                ok=False, status=S.failed, mode=self.mode, message=message, last_error=message,
                transitions=(snapshot.status.value, S.failed.value),
                metadata={"health_category": category},
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode, message=message,
            capabilities=snapshot.capabilities, verified=True, transitions=(snapshot.status.value,),
            metadata={"health_category": "ok"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="Local AI disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )


class RunwayLiveAdapter:
    mode = MODE_LIVE
    requires_oauth = False
    API_BASE = "https://api.dev.runwayml.com/v1"

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate
        ok, message, category = self._verify()
        if not ok:
            return _fail(message, category)
        return _ok(spec, message, token_ref="enc:env:RUNWAY_API_KEY")

    def _verify(self) -> tuple[bool, str, str]:
        key = _env("RUNWAY_API_KEY")
        if not key:
            return False, "RUNWAY_API_KEY is not configured.", "auth_failure"
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT) as client:
                # Organization/tasks listing is a light authenticated probe.
                res = client.get(
                    f"{self.API_BASE}/organization",
                    headers={"Authorization": f"Bearer {key}", "X-Runway-Version": "2024-11-06"},
                )
        except httpx.TimeoutException:
            return False, "Runway request timed out.", "timeout"
        except httpx.HTTPError as exc:
            return False, f"Runway network error: {exc.__class__.__name__}", "network"
        if res.status_code in (401, 403):
            return False, "Runway rejected the API key.", "auth_failure"
        if res.status_code == 429:
            return False, "Runway rate limit reached.", "rate_limit"
        if res.status_code >= 500:
            return False, f"Runway server error ({res.status_code}).", "network"
        # 404 on organization still proves auth routing for some keys — treat 2xx/404 as reachable auth.
        if res.status_code in (200, 201, 204, 404):
            return True, "Runway API key accepted.", "ok"
        if res.status_code < 400:
            return True, "Runway API key verified.", "ok"
        return False, f"Runway returned HTTP {res.status_code}.", "network"

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        ok, message, category = self._verify()
        if not ok:
            status = S.expired if category == "auth_failure" else S.failed
            return AdapterResult(
                ok=False, status=status, mode=self.mode, message=message, last_error=message,
                transitions=(snapshot.status.value, status.value),
                metadata={"health_category": category},
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode, message=message,
            capabilities=snapshot.capabilities, verified=True, transitions=(snapshot.status.value,),
            metadata={"health_category": "ok"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="Runway disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )


class FFmpegLiveAdapter:
    mode = MODE_LIVE
    requires_oauth = False

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate
        ok, message, category, path = self._verify()
        if not ok:
            return _fail(message, category)
        return _ok(spec, message, token_ref="enc:env:FFMPEG_PATH", caps=tuple(spec.mock_capabilities))

    def _verify(self) -> tuple[bool, str, str, str | None]:
        configured = _env("FFMPEG_PATH")
        if not configured:
            return False, "FFMPEG_PATH is not configured.", "auth_failure", None
        path = configured
        if not os.path.isabs(configured) and not os.path.exists(configured):
            found = shutil.which(configured)
            if found:
                path = found
        if not path or not (os.path.isfile(path) or shutil.which(path)):
            # shutil.which may return the path when it's on PATH
            which = shutil.which(configured)
            if which:
                path = which
            else:
                return False, f"FFmpeg binary not found at '{configured}'.", "auth_failure", None
        return True, f"FFmpeg available at {path}.", "ok", path

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        ok, message, category, _ = self._verify()
        if not ok:
            return AdapterResult(
                ok=False, status=S.failed, mode=self.mode, message=message, last_error=message,
                transitions=(snapshot.status.value, S.failed.value),
                metadata={"health_category": category},
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode, message=message,
            capabilities=snapshot.capabilities, verified=True, transitions=(snapshot.status.value,),
            metadata={"health_category": "ok"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="FFmpeg disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )


class WhatsAppLiveAdapter:
    mode = MODE_LIVE
    requires_oauth = False

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate
        ok, message, category = self._verify()
        if not ok:
            return _fail(message, category)
        return _ok(spec, message, token_ref="enc:env:WHATSAPP_ACCESS_TOKEN")

    def _verify(self) -> tuple[bool, str, str]:
        token = _env("WHATSAPP_ACCESS_TOKEN", "WHATSAPP_BUSINESS_TOKEN")
        phone_id = _env("WHATSAPP_PHONE_NUMBER_ID")
        if not token or not phone_id:
            return False, "WhatsApp credentials are incomplete.", "auth_failure"
        url = f"https://graph.facebook.com/v21.0/{phone_id}"
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT) as client:
                res = client.get(url, params={"fields": "id,display_phone_number,verified_name"}, headers={"Authorization": f"Bearer {token}"})
        except httpx.TimeoutException:
            return False, "WhatsApp request timed out.", "timeout"
        except httpx.HTTPError as exc:
            return False, f"WhatsApp network error: {exc.__class__.__name__}", "network"
        if res.status_code in (401, 403):
            return False, "WhatsApp rejected the access token.", "auth_failure"
        if res.status_code == 404:
            return False, "WhatsApp phone number id was not found.", "auth_failure"
        if res.status_code >= 400:
            return False, f"WhatsApp returned HTTP {res.status_code}.", "network"
        payload = res.json() if res.content else {}
        label = payload.get("verified_name") or payload.get("display_phone_number") or phone_id
        return True, f"WhatsApp Business sender verified ({label}).", "ok"

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        ok, message, category = self._verify()
        if not ok:
            status = S.expired if category == "auth_failure" else S.failed
            return AdapterResult(
                ok=False, status=status, mode=self.mode, message=message, last_error=message,
                transitions=(snapshot.status.value, status.value),
                metadata={"health_category": category},
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode, message=message,
            capabilities=snapshot.capabilities, verified=True, transitions=(snapshot.status.value,),
            metadata={"health_category": "ok"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="WhatsApp disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )


class EmailLiveAdapter:
    mode = MODE_LIVE
    requires_oauth = False

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate
        ok, message, category = self._verify()
        if not ok:
            return _fail(message, category)
        return _ok(spec, message, token_ref="enc:env:SMTP")

    def _verify(self) -> tuple[bool, str, str]:
        host = _env("SMTP_HOST")
        user = _env("SMTP_USERNAME", "SMTP_USER")
        password = _env("SMTP_PASSWORD")
        if not host or not user or not password:
            return False, "SMTP credentials are incomplete.", "auth_failure"
        port = int(_env("SMTP_PORT") or "587")
        try:
            if port == 465:
                with smtplib.SMTP_SSL(host, port, timeout=12) as smtp:
                    smtp.login(user, password)
            else:
                with smtplib.SMTP(host, port, timeout=12) as smtp:
                    smtp.ehlo()
                    if smtp.has_extn("starttls"):
                        smtp.starttls()
                        smtp.ehlo()
                    smtp.login(user, password)
        except smtplib.SMTPAuthenticationError:
            return False, "SMTP authentication failed.", "auth_failure"
        except (TimeoutError, socket.timeout, smtplib.SMTPServerDisconnected):
            return False, "SMTP connection timed out.", "timeout"
        except (OSError, smtplib.SMTPException) as exc:
            return False, f"SMTP error: {exc.__class__.__name__}", "network"
        return True, f"SMTP login verified for {user}@{host}.", "ok"

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        if snapshot.status in (S.disconnected, S.connecting):
            return AdapterResult(
                ok=False, status=snapshot.status, mode=self.mode,
                message="Not connected; nothing to test.", last_error="Not connected.",
                transitions=(snapshot.status.value,),
            )
        ok, message, category = self._verify()
        if not ok:
            status = S.expired if category == "auth_failure" else S.failed
            return AdapterResult(
                ok=False, status=status, mode=self.mode, message=message, last_error=message,
                transitions=(snapshot.status.value, status.value),
                metadata={"health_category": category},
            )
        return AdapterResult(
            ok=True, status=snapshot.status, mode=self.mode, message=message,
            capabilities=snapshot.capabilities, verified=True, transitions=(snapshot.status.value,),
            metadata={"health_category": "ok"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="Email disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )


class ChatGPTLiveAdapter:
    """Honest adapter: consumer ChatGPT Sign-in is partner-gated; never claim success from client ids alone."""

    mode = MODE_LIVE
    requires_oauth = False

    def connect(self, spec: ProviderSpec, account_ref: str, simulate: str | None = None) -> AdapterResult:
        del account_ref, simulate, spec
        return AdapterResult(
            ok=False,
            status=S.unavailable,
            mode=MODE_LIVE,
            message=(
                "Sign in with ChatGPT requires an approved OpenAI commercial partnership. "
                "Use the OpenAI connector with an API key for model access."
            ),
            last_error="chatgpt_partner_required",
            transitions=(S.connecting.value, S.unavailable.value),
            metadata={"health_category": "auth_failure", "partner_required": True},
        )

    def test(self, snapshot: AccountSnapshot, simulate: str | None = None) -> AdapterResult:
        del simulate
        return AdapterResult(
            ok=False, status=snapshot.status if snapshot.status != S.connecting else S.unavailable,
            mode=self.mode,
            message="ChatGPT account linking is unavailable without partner access.",
            last_error="chatgpt_partner_required",
            transitions=(snapshot.status.value,),
            metadata={"health_category": "auth_failure"},
        )

    def refresh(self, snapshot: AccountSnapshot) -> AdapterResult:
        return self.test(snapshot)

    def disconnect(self, snapshot: AccountSnapshot) -> AdapterResult:
        del snapshot
        return AdapterResult(
            ok=True, status=S.disconnected, mode=self.mode, message="ChatGPT disconnected.",
            clear_verified=True, clear_token=True, transitions=(S.disconnected.value,),
        )
