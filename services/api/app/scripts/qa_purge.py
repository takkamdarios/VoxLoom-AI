"""Purge disposable QA fixtures for a single run-id. Never touches system agents.

Usage:
  python -m app.scripts.qa_purge --run-id qa_20261220_a --dry-run
  python -m app.scripts.qa_purge --run-id qa_20261220_a --confirm-test-environment
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from sqlalchemy import delete, select

from app.config import get_settings
from app.db import SessionLocal
from app.models.agent import AgentDefinition, AgentTask
from app.models.brand import CreatorProfile, VocabularyRule
from app.models.connection import ConnectionAccount
from app.models.conversation import Conversation, ConversationSequence, Message
from app.models.metrics import MetricObservation
from app.models.user import Membership, SessionToken, User, Workspace

# app/scripts/qa_purge.py -> parents[4] = repository root
MANIFEST_DIR = Path(__file__).resolve().parents[4] / "docs" / "qa_manifests"


def _assert_test_env(confirm: bool) -> None:
    settings = get_settings()
    allow = os.environ.get("VOXLOOM_QA_ALLOW", "").strip() == "1"
    env_ok = settings.app_env.lower() in {"development", "dev", "test", "qa", "local"}
    if not confirm:
        raise SystemExit("Refusing: pass --confirm-test-environment (or use --dry-run)")
    if not (allow or env_ok):
        raise SystemExit(f"Refusing QA purge: app_env={settings.app_env!r}")


def plan_purge(db, run_id: str) -> dict:
    convs = db.execute(select(Conversation).where(Conversation.qa_run_id == run_id)).scalars().all()
    conv_ids = [c.id for c in convs]
    msg_count = 0
    if conv_ids:
        msg_count = len(
            db.execute(select(Message.id).where(Message.qa_run_id == run_id)).scalars().all()
        )
    tasks = db.execute(select(AgentTask).where(AgentTask.qa_run_id == run_id)).scalars().all()
    conns = db.execute(select(ConnectionAccount).where(ConnectionAccount.qa_run_id == run_id)).scalars().all()

    # Workspaces inferred from conversations + slug prefix
    ws_ids = {c.workspace_id for c in convs}
    for c in conns:
        ws_ids.add(c.workspace_id)
    workspaces = []
    if ws_ids:
        workspaces = db.execute(select(Workspace).where(Workspace.id.in_(ws_ids))).scalars().all()
    # Also match slug pattern
    slug_ws = (
        db.execute(select(Workspace).where(Workspace.slug.like(f"%{run_id}%"))).scalars().all()
    )
    for w in slug_ws:
        if w.id not in ws_ids:
            workspaces.append(w)
            ws_ids.add(w.id)

    user_emails = []
    users = db.execute(select(User).where(User.email.like(f"qa.%.{run_id.replace('-', '_').lower()}@example.com"))).scalars().all()
    # Fallback: emails containing run id sanitized
    if not users:
        safe = run_id.replace("-", "_").lower()
        users = db.execute(select(User).where(User.email.like(f"%{safe}%"))).scalars().all()
    user_emails = [u.email for u in users]

    metrics = []
    if ws_ids:
        metrics = (
            db.execute(
                select(MetricObservation).where(
                    MetricObservation.workspace_id.in_(ws_ids),
                    MetricObservation.data_source.like(f"%{run_id}%"),
                )
            )
            .scalars()
            .all()
        )

    return {
        "qa_run_id": run_id,
        "workspace_ids": [str(w.id) for w in workspaces],
        "conversation_ids": [str(c) for c in conv_ids],
        "user_emails": user_emails,
        "counts": {
            "workspaces": len(workspaces),
            "conversations": len(conv_ids),
            "messages": msg_count,
            "tasks": len(tasks),
            "connections": len(conns),
            "users": len(users),
            "metrics": len(metrics),
        },
        "preserves": {
            "system_agents": db.execute(select(AgentDefinition)).scalars().all().__len__(),
        },
        "_rows": {
            "workspaces": workspaces,
            "users": users,
            "conversations": convs,
            "tasks": tasks,
            "connections": conns,
            "metrics": metrics,
        },
    }


def execute_purge(db, plan: dict) -> dict:
    run_id = plan["qa_run_id"]
    rows = plan["_rows"]

    # Messages first
    db.execute(delete(Message).where(Message.qa_run_id == run_id))
    conv_ids = [c.id for c in rows["conversations"]]
    if conv_ids:
        db.execute(delete(ConversationSequence).where(ConversationSequence.conversation_id.in_(conv_ids)))
        db.execute(delete(Conversation).where(Conversation.id.in_(conv_ids)))

    for t in rows["tasks"]:
        db.delete(t)
    for c in rows["connections"]:
        db.delete(c)
    for m in rows["metrics"]:
        db.delete(m)

    ws_ids = [w.id for w in rows["workspaces"]]
    if ws_ids:
        db.execute(delete(CreatorProfile).where(CreatorProfile.workspace_id.in_(ws_ids)))
        db.execute(delete(VocabularyRule).where(VocabularyRule.workspace_id.in_(ws_ids)))
        db.execute(delete(Membership).where(Membership.workspace_id.in_(ws_ids)))
        # Also delete memberships for QA users on any workspace
        user_ids = [u.id for u in rows["users"]]
        if user_ids:
            db.execute(delete(Membership).where(Membership.user_id.in_(user_ids)))
            db.execute(delete(SessionToken).where(SessionToken.user_id.in_(user_ids)))
        for w in rows["workspaces"]:
            db.delete(w)
        for u in rows["users"]:
            db.delete(u)

    # Restore temporary __disabled__ markers only when no other QA runs remain.
    # Purging run A while run B is active must keep the Partner Blocked fixture intact.
    remaining = db.execute(
        select(Conversation.id).where(Conversation.qa_run_id.is_not(None)).limit(1)
    ).first()
    if remaining is None:
        partner = db.execute(
            select(AgentDefinition).where(AgentDefinition.agent_key == "partner")
        ).scalar_one_or_none()
        if partner and partner.allowed_tools and "__disabled__" in partner.allowed_tools:
            partner.allowed_tools = [t for t in partner.allowed_tools if t != "__disabled__"]

    db.flush()
    return {k: v for k, v in plan.items() if not k.startswith("_")}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--confirm-test-environment", action="store_true")
    args = parser.parse_args(argv)

    if args.dry_run:
        pass
    else:
        _assert_test_env(args.confirm_test_environment)

    db = SessionLocal()
    try:
        plan = plan_purge(db, args.run_id)
        public = {k: v for k, v in plan.items() if not k.startswith("_")}
        if args.dry_run:
            print(json.dumps({"dry_run": True, **public}, indent=2))
            return
        result = execute_purge(db, plan)
        db.commit()
        manifest = MANIFEST_DIR / f"{args.run_id}.json"
        if manifest.exists():
            manifest.unlink()
        # Verify residual
        residual_msgs = db.execute(select(Message.id).where(Message.qa_run_id == args.run_id)).scalars().all()
        residual_convs = db.execute(select(Conversation.id).where(Conversation.qa_run_id == args.run_id)).scalars().all()
        agents = len(db.execute(select(AgentDefinition)).scalars().all())
        print(
            json.dumps(
                {
                    "ok": True,
                    "purged": result["counts"],
                    "residual_messages": len(residual_msgs),
                    "residual_conversations": len(residual_convs),
                    "system_agents_remaining": agents,
                },
                indent=2,
            )
        )
        if residual_msgs or residual_convs:
            raise SystemExit("Purge incomplete — residual fixture rows remain")
    finally:
        db.close()


if __name__ == "__main__":
    main(sys.argv[1:])
