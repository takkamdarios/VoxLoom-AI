"""Default seed entrypoint — permanent agents only.

Demo/QA fixtures are opt-in via `python -m app.scripts.qa_seed --run-id <id>`.
The legacy `--with-demo` flag still creates the disposable DEMO workspace for local demos.
"""

from __future__ import annotations

import argparse
import sys

from app.db import SessionLocal
from app.scripts.bootstrap_agents import seed_agents


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="VoxLoom permanent seed (agents only by default)")
    parser.add_argument(
        "--with-demo",
        action="store_true",
        help="Also create the disposable DEMO workspace (not for production/normal startup)",
    )
    args = parser.parse_args(argv)

    db = SessionLocal()
    try:
        created = seed_agents(db)
        if args.with_demo:
            from app.scripts.demo_seed import seed_demo

            seed_demo(db)
            print("DEMO workspace seeded (disposable). Login: demo@example.com / demo-password-change-me")
        db.commit()
        from app.agents.registry import AGENTS

        print(f"Seed complete. New agents inserted: {created}. Total registry: {len(AGENTS)}.")
        if not args.with_demo:
            print("No demo user/metrics created. Use --with-demo or qa_seed for fixtures.")
    finally:
        db.close()


if __name__ == "__main__":
    main(sys.argv[1:])
