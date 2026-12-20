"""Isolated QA fixture seeder. Opt-in only. Requires --run-id and test environment markers.

Usage:
  python -m app.scripts.qa_seed --run-id qa_20261220_a --confirm-test-environment

Refuses to run unless APP_ENV is development/test/qa OR VOXLOOM_QA_ALLOW=1.
Never seeds without an explicit run id. All disposable rows carry qa_run_id.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models.agent import AgentDefinition, AgentRuntimeStatus, AgentTask, TaskStatus
from app.models.brand import CreatorProfile, VocabularyRule
from app.models.connection import ConnectionAccount, ConnectionStatus, ProviderKey
from app.models.conversation import Conversation, ConversationKind, ConversationSequence, Message, MessageAuthorType
from app.models.metrics import MetricObservation
from app.models.user import Membership, Role, User, Workspace
from app.scripts.bootstrap_agents import seed_agents
from app.security import hash_password
from app.services.war_room import allocate_sequences, preview_text


# app/scripts/qa_seed.py -> parents[0]=scripts, [1]=app, [2]=api, [3]=services, [4]=repo root
MANIFEST_DIR = Path(__file__).resolve().parents[4] / "docs" / "qa_manifests"

ROLES = [Role.owner, Role.editor, Role.moderator, Role.analyst]


def _assert_test_env(confirm: bool) -> None:
    settings = get_settings()
    allow = os.environ.get("VOXLOOM_QA_ALLOW", "").strip() == "1"
    env_ok = settings.app_env.lower() in {"development", "dev", "test", "qa", "local"}
    if not confirm:
        raise SystemExit("Refusing: pass --confirm-test-environment")
    if not (allow or env_ok):
        raise SystemExit(
            f"Refusing QA seed: app_env={settings.app_env!r}. "
            "Set APP_ENV=test|qa|development or VOXLOOM_QA_ALLOW=1"
        )


def _email(run_id: str, local: str) -> str:
    safe = run_id.replace("-", "_").lower()
    return f"qa.{local}.{safe}@example.com"


def seed_qa(db, run_id: str) -> dict:
    seed_agents(db)
    db.flush()

    # Disable one agent for mention-rejection scenarios (temporary marker in tools).
    disabled = db.execute(select(AgentDefinition).where(AgentDefinition.agent_key == "partner")).scalar_one()
    tools = list(disabled.allowed_tools or [])
    if "__disabled__" not in tools:
        tools.append("__disabled__")
        disabled.allowed_tools = tools

    workspaces: list[Workspace] = []
    users: list[User] = []
    memberships: list[Membership] = []

    # 3 fictional workspaces
    for i, (name, slug) in enumerate(
        [
            ("QA Nova Creators", f"qa-nova-{run_id}"),
            ("QA Agency North", f"qa-agency-{run_id}"),
            ("QA Solo Studio", f"qa-solo-{run_id}"),
        ]
    ):
        ws = Workspace(
            name=name,
            slug=slug[:80],
            timezone="Europe/Brussels",
            is_demo=True,  # mark disposable
        )
        # Tag via name prefix; also store run id in creator profiles
        db.add(ws)
        db.flush()
        workspaces.append(ws)

    # 10 users across roles + multi-workspace + outsider
    password = hash_password(f"qa-temp-{run_id}")
    role_cycle = [Role.owner, Role.editor, Role.moderator, Role.analyst, Role.editor, Role.moderator, Role.analyst]
    for i in range(7):
        u = User(
            email=_email(run_id, f"user{i}"),
            password_hash=password,
            display_name=f"QA User {i}",
            locale="fr" if i % 2 else "en",
        )
        db.add(u)
        db.flush()
        users.append(u)
        db.add(Membership(workspace_id=workspaces[i % 3].id, user_id=u.id, role=role_cycle[i]))

    multi = User(
        email=_email(run_id, "multi"),
        password_hash=password,
        display_name="QA Multi Workspace",
        locale="en",
    )
    db.add(multi)
    db.flush()
    users.append(multi)
    for ws in workspaces[:2]:
        db.add(Membership(workspace_id=ws.id, user_id=multi.id, role=Role.editor))

    outsider = User(
        email=_email(run_id, "outsider"),
        password_hash=password,
        display_name="QA Outsider",
        locale="en",
    )
    db.add(outsider)
    db.flush()
    users.append(outsider)
    # no memberships

    owner0 = users[0]

    # Brand + vocab on each workspace
    for ws in workspaces:
        db.add(
            CreatorProfile(
                workspace_id=ws.id,
                version=1,
                brand_name=f"TEST {ws.name}",
                niche="synthetic QA niche",
                goals="qa isolation",
                tone="neutral",
                formality="formal",
                language="en",
                allowed_topics=["qa"],
                style_notes=f"qa_run_id={run_id}",
                approval_required=True,
                is_current=True,
            )
        )
        db.add(
            VocabularyRule(
                workspace_id=ws.id,
                version=1,
                forbidden_words=["guaranteed viral", "qa-forbidden-phrase"],
                replacements={},
                preferred_vocabulary=["evidence"],
                emoji_policy="sparse",
                hashtag_policy="relevant-only",
                platform_overrides={},
                is_current=True,
            )
        )

    # Connections (mock) on first workspace
    for pk, status in [
        (ProviderKey.tiktok, ConnectionStatus.mock_authorized),
        (ProviderKey.instagram, ConnectionStatus.expired),
        (ProviderKey.youtube, ConnectionStatus.failed),
        (ProviderKey.openai, ConnectionStatus.mock_authorized),
        (ProviderKey.whatsapp, ConnectionStatus.needs_permission),
    ]:
        db.add(
            ConnectionAccount(
                workspace_id=workspaces[0].id,
                provider_key=pk,
                display_name=f"TEST {pk.value}",
                account_ref=f"qa-{pk.value}-{run_id}",
                status=status,
                capabilities=["read"] if status == ConnectionStatus.mock_authorized else [],
                is_mock=True,
                qa_run_id=run_id,
                encrypted_token_ref=f"enc:mock:{pk.value}:{run_id[:8]}",
                metadata_json={"label": "TEST ONLY", "qa_run_id": run_id},
            )
        )

    # Conversations: 15+ rooms
    convs: list[Conversation] = []
    room_specs = [
        ("LoomCircle Main", ConversationKind.war_room, []),
        ("Atlas DM", ConversationKind.agent_dm, ["atlas"]),
        ("Radar DM", ConversationKind.agent_dm, ["radar"]),
        ("Campaign Launch", ConversationKind.project, ["spark", "draft", "caption"]),
        ("Judge Review", ConversationKind.war_room, ["judge", "lexis"]),
        ("FR Briefing", ConversationKind.war_room, []),
        ("Archived Sprint", ConversationKind.war_room, []),
        ("Sentinel Ops", ConversationKind.war_room, ["sentinel"]),
        ("Media Pipeline", ConversationKind.project, ["cutter", "subtitle", "motion"]),
        ("Inbox Triage", ConversationKind.war_room, ["triage", "lia"]),
        ("Partner Blocked", ConversationKind.agent_dm, ["partner"]),
        ("Stress Pagination", ConversationKind.war_room, []),
        ("Agency Sync", ConversationKind.war_room, ["nexus"]),
        ("Budget Check", ConversationKind.war_room, ["budget"]),
        ("Notify Desk", ConversationKind.war_room, ["notify"]),
        ("Vision Board", ConversationKind.project, ["vision", "canvas"]),
    ]
    for title, kind, agents in room_specs:
        c = Conversation(
            workspace_id=workspaces[0].id,
            kind=kind,
            title=f"TEST {title}",
            created_by_user_id=owner0.id,
            participant_agent_keys=agents,
            pinned=title.startswith("LoomCircle"),
            status="active",
            qa_run_id=run_id,
        )
        if title.startswith("Archived"):
            c.archived_at = datetime.now(UTC)
            c.status = "archived"
        db.add(c)
        db.flush()
        db.add(ConversationSequence(conversation_id=c.id, next_sequence=1))
        convs.append(c)

    # Seed varied messages (~200+) across rooms; 550+ on stress room
    total_messages = 0
    for idx, conv in enumerate(convs):
        if conv.title.endswith("Stress Pagination"):
            n = 560
        elif idx < 5:
            n = 25
        else:
            n = 12
        seqs = allocate_sequences(db, conv.id, n)
        for j, seq in enumerate(seqs):
            if j % 5 == 0:
                body = f"SYSTEM checkpoint {j} for {run_id}"
                m = Message(
                    workspace_id=workspaces[0].id,
                    conversation_id=conv.id,
                    author_type=MessageAuthorType.system,
                    author_display_name="VoxLoom System",
                    body=body,
                    sequence=seq,
                    mentions=[],
                    event_kind="system",
                    status="delivered",
                    qa_run_id=run_id,
                )
            elif j % 3 == 0:
                agent_key = (conv.participant_agent_keys or ["radar"])[0]
                m = Message(
                    workspace_id=workspaces[0].id,
                    conversation_id=conv.id,
                    author_type=MessageAuthorType.agent,
                    author_agent_key=agent_key,
                    author_display_name=agent_key.capitalize(),
                    body=f"Synthetic agent note #{j}: processed request (TEST SIMULATION).",
                    sequence=seq,
                    mentions=[],
                    event_kind="ack",
                    status="delivered",
                    task_event={
                        "type": "ack",
                        "mode": "deterministic_mock",
                        "label": "TEST SIMULATION",
                        "status": "queued",
                        "agent_key": agent_key,
                    },
                    qa_run_id=run_id,
                )
            else:
                text = (
                    f"Bonjour QA #{j} — please @radar scan 🚀"
                    if j % 7 == 0
                    else f"Human message #{j}\nmultiline\n`code` for run {run_id}"
                )
                m = Message(
                    workspace_id=workspaces[0].id,
                    conversation_id=conv.id,
                    author_type=MessageAuthorType.human,
                    author_user_id=owner0.id,
                    author_display_name=owner0.display_name,
                    body=text,
                    sequence=seq,
                    mentions=["radar"] if "@radar" in text.lower() else [],
                    event_kind="human_message",
                    status="delivered",
                    qa_run_id=run_id,
                )
            db.add(m)
            total_messages += 1
            if j == n - 1:
                conv.last_message_preview = preview_text(m.body)
                conv.last_message_at = datetime.now(UTC)

    # 25+ tasks
    task_statuses = [
        TaskStatus.queued,
        TaskStatus.running,
        TaskStatus.waiting_for_human,
        TaskStatus.needs_revision,
        TaskStatus.blocked,
        TaskStatus.failed,
        TaskStatus.cancelled,
        TaskStatus.succeeded,
        TaskStatus.approved,
        TaskStatus.uncertain,
    ]
    agent_keys = [a.agent_key for a in db.execute(select(AgentDefinition)).scalars().all()[:30]]
    for i in range(28):
        st = task_statuses[i % len(task_statuses)]
        db.add(
            AgentTask(
                workspace_id=workspaces[0].id,
                conversation_id=convs[i % len(convs)].id,
                agent_key=agent_keys[i % len(agent_keys)],
                title=f"TEST task {i} ({st.value})",
                status=st,
                runtime_status=AgentRuntimeStatus.idle,
                payload={"qa_run_id": run_id, "synthetic": True},
                result_summary="synthetic" if st == TaskStatus.succeeded else None,
                error_summary="synthetic failure" if st == TaskStatus.failed else None,
                qa_run_id=run_id,
            )
        )

    # Analytics: 30 days + regression fixture 64800 / 4360
    start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=29)
    for day_i in range(30):
        day = start + timedelta(days=day_i)
        views = 2000 + day_i * 50
        db.add(
            MetricObservation(
                workspace_id=workspaces[0].id,
                provider="qa_fixture",
                account_ref=f"qa-{run_id}",
                metric_name="views",
                metric_unit="count",
                value=Decimal(views),
                interval_start=day,
                interval_end=day + timedelta(days=1),
                is_demo=True,
                data_source=f"qa/{run_id}",
                freshness_label="qa",
            )
        )
    # Canonical regression totals (separate observation window)
    for name, value in (("views", 64800), ("likes", 3000), ("comments", 920), ("shares", 440)):
        db.add(
            MetricObservation(
                workspace_id=workspaces[0].id,
                provider="qa_fixture",
                account_ref=f"qa-regression-{run_id}",
                metric_name=name,
                metric_unit="count",
                value=Decimal(value),
                interval_start=start,
                interval_end=start + timedelta(days=30),
                is_demo=True,
                data_source=f"qa/{run_id}/regression",
                freshness_label="qa",
            )
        )
    # 4360 interactions = 3000+920+440

    manifest = {
        "qa_run_id": run_id,
        "created_at": datetime.now(UTC).isoformat(),
        "workspace_ids": [str(w.id) for w in workspaces],
        "workspace_slugs": [w.slug for w in workspaces],
        "user_emails": [u.email for u in users],
        "outsider_email": outsider.email,
        "conversation_ids": [str(c.id) for c in convs],
        "counts": {
            "workspaces": len(workspaces),
            "users": len(users),
            "conversations": len(convs),
            "messages": total_messages,
            "tasks": 28,
            "connections": 5,
        },
        "password_hint": "qa-temp-<run_id> (not a secret store — rotate after purge)",
        "label": "TEST/DEMO disposable",
    }
    return manifest


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--confirm-test-environment", action="store_true")
    args = parser.parse_args(argv)
    _assert_test_env(args.confirm_test_environment)

    db = SessionLocal()
    try:
        # Idempotent: if run already present, refuse duplicate unless purged
        existing = (
            db.execute(select(Conversation).where(Conversation.qa_run_id == args.run_id).limit(1)).scalar_one_or_none()
        )
        if existing:
            raise SystemExit(f"Run {args.run_id} already seeded. Purge first.")
        manifest = seed_qa(db, args.run_id)
        db.commit()
        MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
        path = MANIFEST_DIR / f"{args.run_id}.json"
        path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(json.dumps({"ok": True, "manifest": str(path), **manifest["counts"]}, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main(sys.argv[1:])
