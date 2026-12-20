"""Seed agent definitions + DEMO workspace. Safe to re-run."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.agents.registry import AGENTS
from app.db import SessionLocal
from app.models.agent import AgentDefinition
from app.models.brand import CreatorProfile, VocabularyRule
from app.models.metrics import MetricObservation
from app.models.user import Membership, Role, User, Workspace
from app.security import hash_password
from app.services.demo_metrics import DEMO_COMMENTS, DEMO_DAILY_VIEWS, DEMO_LIKES, DEMO_SHARES


def seed_agents(db) -> int:
    created = 0
    for spec in AGENTS:
        existing = db.execute(
            select(AgentDefinition).where(AgentDefinition.agent_key == spec["agent_key"])
        ).scalar_one_or_none()
        if existing:
            existing.name = spec["name"]
            existing.department = spec["department"]
            existing.role_description = spec["role_description"]
            existing.system_instruction = spec["system_instruction"]
            existing.allowed_tools = spec["allowed_tools"]
            existing.supervisor_key = spec.get("supervisor_key")
            existing.requires_review = spec.get("requires_review", True)
            existing.sort_order = spec["sort_order"]
            continue
        db.add(
            AgentDefinition(
                agent_key=spec["agent_key"],
                name=spec["name"],
                department=spec["department"],
                role_description=spec["role_description"],
                system_instruction=spec["system_instruction"],
                allowed_tools=spec["allowed_tools"],
                supervisor_key=spec.get("supervisor_key"),
                requires_review=spec.get("requires_review", True),
                sort_order=spec["sort_order"],
                input_schema={"type": "object"},
                output_schema={"type": "object"},
            )
        )
        created += 1
    return created


def seed_demo(db) -> None:
    user = db.execute(select(User).where(User.email == "demo@example.com")).scalar_one_or_none()
    if not user:
        user = User(
            email="demo@example.com",
            password_hash=hash_password("demo-password-change-me"),
            display_name="Demo Creator",
            locale="en",
        )
        db.add(user)
        db.flush()

    workspace = db.execute(select(Workspace).where(Workspace.slug == "demo")).scalar_one_or_none()
    if not workspace:
        workspace = Workspace(
            name="VoxLoom DEMO",
            slug="demo",
            timezone="Europe/Brussels",
            is_demo=True,
        )
        db.add(workspace)
        db.flush()

    membership = (
        db.execute(
            select(Membership).where(
                Membership.workspace_id == workspace.id, Membership.user_id == user.id
            )
        ).scalar_one_or_none()
    )
    if not membership:
        db.add(Membership(workspace_id=workspace.id, user_id=user.id, role=Role.owner))

    profile = (
        db.execute(
            select(CreatorProfile).where(
                CreatorProfile.workspace_id == workspace.id, CreatorProfile.is_current.is_(True)
            )
        ).scalar_one_or_none()
    )
    if not profile:
        db.add(
            CreatorProfile(
                workspace_id=workspace.id,
                version=1,
                brand_name="VoxLoom DEMO",
                niche="AI productivity for creators",
                goals="Grow authorized organic reach with evidence-backed content",
                tone="clear, premium, practical",
                formality="semi-formal",
                language="en",
                allowed_topics=["creator tools", "audience research", "content systems"],
                style_notes="Dark dashboard aesthetic; no hype claims without evidence.",
                approval_required=True,
                is_current=True,
            )
        )

    vocab = (
        db.execute(
            select(VocabularyRule).where(
                VocabularyRule.workspace_id == workspace.id, VocabularyRule.is_current.is_(True)
            )
        ).scalar_one_or_none()
    )
    if not vocab:
        db.add(
            VocabularyRule(
                workspace_id=workspace.id,
                version=1,
                forbidden_words=["guaranteed viral", "get rich quick", "hack the algorithm"],
                replacements={"guaranteed viral": "evidence-supported growth"},
                preferred_vocabulary=["signal", "evidence", "approval", "workspace"],
                emoji_policy="sparse",
                hashtag_policy="relevant-only",
                platform_overrides={},
                is_current=True,
            )
        )

    # Persist DEMO daily views for provenance (not mixed into non-demo workspaces)
    existing = (
        db.execute(
            select(MetricObservation).where(
                MetricObservation.workspace_id == workspace.id,
                MetricObservation.is_demo.is_(True),
                MetricObservation.metric_name == "views",
            )
        )
        .scalars()
        .all()
    )
    if not existing:
        start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)
        for i, views in enumerate(DEMO_DAILY_VIEWS):
            day = start + timedelta(days=i)
            db.add(
                MetricObservation(
                    workspace_id=workspace.id,
                    provider="demo_fixture",
                    account_ref="demo",
                    metric_name="views",
                    metric_unit="count",
                    value=Decimal(views),
                    interval_start=day,
                    interval_end=day + timedelta(days=1),
                    is_demo=True,
                    data_source="fixtures/demo_metrics",
                    freshness_label="demo",
                )
            )
        for name, value in (
            ("likes", DEMO_LIKES),
            ("comments", DEMO_COMMENTS),
            ("shares", DEMO_SHARES),
        ):
            db.add(
                MetricObservation(
                    workspace_id=workspace.id,
                    provider="demo_fixture",
                    account_ref="demo",
                    metric_name=name,
                    metric_unit="count",
                    value=Decimal(value),
                    interval_start=start,
                    interval_end=start + timedelta(days=7),
                    is_demo=True,
                    data_source="fixtures/demo_metrics",
                    freshness_label="demo",
                )
            )


def main() -> None:
    db = SessionLocal()
    try:
        created = seed_agents(db)
        seed_demo(db)
        db.commit()
        print(f"Seed complete. New agents inserted: {created}. Total registry: {len(AGENTS)}.")
        print("DEMO login: demo@example.com / demo-password-change-me")
    finally:
        db.close()


if __name__ == "__main__":
    main()
