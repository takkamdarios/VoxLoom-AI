"""Verify that no disposable QA fixture rows remain and the 35-agent system roster is intact.

Read-only. Safe to run against any database (it never writes).

Usage:
  python -m app.scripts.qa_verify_clean                    # any qa_run_id residue at all
  python -m app.scripts.qa_verify_clean --run-id qa_x      # residue of one run only

Exit code 0 => clean; 1 => residue found or the agent roster is not exactly 35.
"""

from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy import func, select

from app.agents.registry import expected_agent_count
from app.models.agent import AgentDefinition, AgentTask
from app.models.connection import ConnectionAccount
from app.models.conversation import Conversation, Message


def _count(db, model, run_id: str | None) -> int:
    col = model.qa_run_id
    cond = col.is_not(None) if run_id is None else (col == run_id)
    return int(db.execute(select(func.count()).select_from(model).where(cond)).scalar() or 0)


def verify_clean(db, run_id: str | None = None) -> dict:
    """Return a report dict; ``ok`` is True only when there is zero residue and 35 agents exist."""
    residual = {
        "messages": _count(db, Message, run_id),
        "conversations": _count(db, Conversation, run_id),
        "tasks": _count(db, AgentTask, run_id),
        "connections": _count(db, ConnectionAccount, run_id),
    }
    agents = int(db.execute(select(func.count()).select_from(AgentDefinition)).scalar() or 0)
    expected = expected_agent_count()
    problems: list[str] = []
    for name, value in residual.items():
        if value:
            problems.append(f"{value} {name} still carry qa_run_id")
    if agents != expected:
        problems.append(f"agent roster has {agents} rows, expected {expected}")
    return {
        "ok": not problems,
        "qa_run_id": run_id,
        "residual": residual,
        "agents_present": agents,
        "agents_expected": expected,
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run-id", default=None, help="Limit the residue check to a single qa_run_id")
    args = parser.parse_args(argv)

    from app.db import SessionLocal  # imported lazily so unit tests can call verify_clean() directly

    db = SessionLocal()
    try:
        report = verify_clean(db, args.run_id)
    finally:
        db.close()
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
