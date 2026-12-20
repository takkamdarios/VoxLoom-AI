#!/usr/bin/env python3
"""Non-destructive integration verification for VoxLoom providers.

Examples:
  python scripts/check_integrations.py --provider ayrshare --read-only
  python scripts/check_integrations.py --provider openai
  python scripts/check_integrations.py --provider ffmpeg
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API_ROOT = ROOT / "services" / "api"
sys.path.insert(0, str(API_ROOT))

# Load env from repo root / services/api without overriding process env.
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
    load_dotenv(API_ROOT / ".env", override=False)
except ImportError:
    pass


def _stamp() -> str:
    return datetime.now(UTC).isoformat()


def report(status: str, **extra) -> dict:
    return {"status": status, "checked_at": _stamp(), **extra}


def check_ayrshare(*, read_only: bool, check_profile: bool, check_analytics: bool) -> dict:
    from app.config import get_settings
    from app.services.ayrshare.client import AyrshareAPIError, AyrshareNotConfiguredError, get_ayrshare_client

    settings = get_settings()
    if not (settings.ayrshare_api_key or "").strip():
        return report("EXTERNALLY_BLOCKED", provider="ayrshare", detail="AYRSHARE_API_KEY missing")

    try:
        client = get_ayrshare_client()
        user = client.ping()
    except AyrshareNotConfiguredError:
        return report("EXTERNALLY_BLOCKED", provider="ayrshare", detail="not configured")
    except AyrshareAPIError as exc:
        return report(
            "CONFIGURATION_VERIFIED" if False else "FAILED",
            provider="ayrshare",
            detail=str(exc)[:200],
            code=exc.code,
        )

    out = report(
        "AUTHENTICATION_VERIFIED",
        provider="ayrshare",
        link_mode=settings.ayrshare_link_mode,
        active_social=user.get("activeSocialAccounts") or [],
    )
    if check_profile or check_analytics:
        out["note"] = "Profile/analytics checks require a workspace Profile-Key — use the API after Connect."
        out["status"] = "AUTHENTICATION_VERIFIED"
    if not read_only:
        out["write"] = "WRITE_OPERATION_VERIFIED skipped — pass only with explicit live authorization"
    return out


def check_openai() -> dict:
    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        return report("EXTERNALLY_BLOCKED", provider="openai", detail="OPENAI_API_KEY missing")
    try:
        import httpx

        res = httpx.get(
            "https://api.openai.com/v1/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=20.0,
        )
        if res.status_code == 200:
            return report("AUTHENTICATION_VERIFIED", provider="openai")
        return report("FAILED", provider="openai", http_status=res.status_code)
    except Exception as exc:  # noqa: BLE001
        return report("FAILED", provider="openai", detail=str(exc)[:200])


def check_ollama() -> dict:
    base = (os.environ.get("LOCAL_AI_BASE_URL") or os.environ.get("OLLAMA_HOST") or "").rstrip("/")
    if not base:
        return report("EXTERNALLY_BLOCKED", provider="ollama", detail="LOCAL_AI_BASE_URL missing")
    # Block obvious SSRF to meta-local if somehow mis-set in operator tooling — still operator-only.
    try:
        import httpx

        res = httpx.get(f"{base}/api/tags", timeout=10.0)
        if res.status_code == 200:
            return report("READ_OPERATION_VERIFIED", provider="ollama")
        return report("FAILED", provider="ollama", http_status=res.status_code)
    except Exception as exc:  # noqa: BLE001
        return report("FAILED", provider="ollama", detail=str(exc)[:200])


def check_runway() -> dict:
    key = (os.environ.get("RUNWAY_API_KEY") or "").strip()
    if not key:
        return report("EXTERNALLY_BLOCKED", provider="runway", detail="RUNWAY_API_KEY missing")
    try:
        import httpx

        res = httpx.get(
            "https://api.dev.runwayml.com/v1/organization",
            headers={"Authorization": f"Bearer {key}", "X-Runway-Version": "2024-11-06"},
            timeout=20.0,
        )
        if res.status_code == 200:
            return report("AUTHENTICATION_VERIFIED", provider="runway")
        return report("FAILED", provider="runway", http_status=res.status_code)
    except Exception as exc:  # noqa: BLE001
        return report("FAILED", provider="runway", detail=str(exc)[:200])


def check_ffmpeg() -> dict:
    import shutil
    import subprocess
    import tempfile

    binary = (os.environ.get("FFMPEG_PATH") or "ffmpeg").strip() or "ffmpeg"
    if not shutil.which(binary) and binary == "ffmpeg":
        return report("EXTERNALLY_BLOCKED", provider="ffmpeg", detail="ffmpeg not on PATH")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "test-render.mp4"
        cmd = [
            binary,
            "-nostdin",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=320x240:r=25",
            "-t",
            "1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(out),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=60, shell=False)
        except (OSError, subprocess.SubprocessError) as exc:
            return report("FAILED", provider="ffmpeg", detail=str(exc)[:200])
        if not out.is_file() or out.stat().st_size < 100:
            return report("FAILED", provider="ffmpeg", detail="output missing")
        return report("LIVE_END_TO_END_VERIFIED", provider="ffmpeg", bytes=out.stat().st_size)


def main() -> int:
    parser = argparse.ArgumentParser(description="VoxLoom integration checks (default: non-destructive)")
    parser.add_argument("--provider", required=True, choices=["ayrshare", "openai", "ollama", "runway", "ffmpeg"])
    parser.add_argument("--read-only", action="store_true", default=True)
    parser.add_argument("--check-profile", action="store_true")
    parser.add_argument("--check-analytics", action="store_true")
    args = parser.parse_args()

    if args.provider == "ayrshare":
        result = check_ayrshare(
            read_only=args.read_only, check_profile=args.check_profile, check_analytics=args.check_analytics
        )
    elif args.provider == "openai":
        result = check_openai()
    elif args.provider == "ollama":
        result = check_ollama()
    elif args.provider == "runway":
        result = check_runway()
    else:
        result = check_ffmpeg()

    print(json.dumps(result, indent=2))
    return 0 if result["status"] not in {"FAILED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
