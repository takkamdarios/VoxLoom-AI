"""Permanent reference data only: upsert the 35 system agent definitions.

Does NOT create demo users, workspaces, metrics, or conversations.
Safe for normal application startup.
"""

from __future__ import annotations

from sqlalchemy import select

from app.agents.registry import AGENTS
from app.db import SessionLocal
from app.models.agent import AgentDefinition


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


def main() -> None:
    db = SessionLocal()
    try:
        created = seed_agents(db)
        db.commit()
        print(f"Bootstrap complete. New agents inserted: {created}. Total registry: {len(AGENTS)}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
