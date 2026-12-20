"""Isolated DEMO fixture metrics — never used as live production stats."""

from __future__ import annotations

DEMO_DAILY_VIEWS = [6200, 7400, 8100, 10300, 9700, 11500, 11600]
DEMO_LIKES = 3600
DEMO_COMMENTS = 480
DEMO_SHARES = 280
DEMO_ACTIONABLE = 120
DEMO_ANSWERED = 92
DEMO_PENDING = 28


def compute_demo_metrics() -> dict:
    total_views = sum(DEMO_DAILY_VIEWS)
    interactions = DEMO_LIKES + DEMO_COMMENTS + DEMO_SHARES
    engagement = (interactions / total_views) * 100 if total_views else None
    reply_rate = (DEMO_ANSWERED / DEMO_ACTIONABLE) * 100 if DEMO_ACTIONABLE else None
    return {
        "label": "DEMO",
        "workspace_slug": "demo",
        "is_demo": True,
        "daily_views": [{"day_index": i + 1, "views": v} for i, v in enumerate(DEMO_DAILY_VIEWS)],
        "total_views": total_views,
        "likes": DEMO_LIKES,
        "comments": DEMO_COMMENTS,
        "shares": DEMO_SHARES,
        "interactions": interactions,
        "engagement_by_views_pct": round(engagement, 2) if engagement is not None else None,
        "actionable_comments": DEMO_ACTIONABLE,
        "answered_comments": DEMO_ANSWERED,
        "reply_rate_pct": round(reply_rate, 2) if reply_rate is not None else None,
        "pending_actions": DEMO_PENDING,
        "provenance": "fixtures/demo_metrics — deterministic seed for rendering and math tests",
        "disclaimer": "DEMO workspace only. Not live platform statistics.",
    }
