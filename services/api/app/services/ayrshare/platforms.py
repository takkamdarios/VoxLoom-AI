"""Platform identifiers exposed through Ayrshare (first wave + extensible)."""

from __future__ import annotations

# First-wave networks implemented in VoxLoom Connections.
AYRSHARE_SOCIAL_PLATFORMS = frozenset({"tiktok", "instagram", "facebook", "youtube"})

# Ayrshare API platform strings (may differ from VoxLoom keys for some networks later).
VOXLOOM_TO_AYRSHARE: dict[str, str] = {
    "tiktok": "tiktok",
    "instagram": "instagram",
    "facebook": "facebook",
    "youtube": "youtube",
    "linkedin": "linkedin",
    "threads": "threads",
    "pinterest": "pinterest",
    "bluesky": "bluesky",
    "reddit": "reddit",
    "snapchat": "snapchat",
    "telegram": "telegram",
    "gmb": "gmb",
    "twitter": "twitter",
    "x": "twitter",
}

# Default capabilities once a platform account is verified linked via Ayrshare.
PLATFORM_CAPABILITIES: dict[str, tuple[str, ...]] = {
    "tiktok": ("analytics_read", "comments_read", "publish", "schedule"),
    "instagram": ("insights_read", "comments_read", "publish", "schedule"),
    "facebook": ("page_insights_read", "comments_read", "publish", "schedule"),
    "youtube": ("analytics_read", "comments_read", "publish", "schedule"),
}


def is_ayrshare_social(provider_key: str) -> bool:
    return provider_key in AYRSHARE_SOCIAL_PLATFORMS


def ayrshare_platform(provider_key: str) -> str:
    return VOXLOOM_TO_AYRSHARE.get(provider_key, provider_key)
