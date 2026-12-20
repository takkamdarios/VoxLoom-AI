"""Render docs/QA_TEST_MATRIX.md from a pytest JUnit XML file of the QA matrix run.

Status is derived ONLY from the recorded results; a scenario with no recorded result is reported SKIPPED (not run).

Usage (from services/api):
  python -m pytest -q --tb=line --junitxml=<xml>
  python -m app.scripts.qa_matrix_report --junit <xml> --out ../../docs/QA_TEST_MATRIX.md --command "<cmd>"

Mapping: failed/error -> FAIL; skipped with 'BLOCKED_EXTERNAL' -> BLOCKED; any other skip -> SKIPPED; else PASS.
A scenario made of several test items (D10) is FAIL if any item failed, else BLOCKED/SKIPPED if any item was
skipped, else PASS.
"""

from __future__ import annotations

import argparse
import collections
import importlib.util
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[2]
ID_RE = re.compile(r"test_([A-L]\d{2})_")


def _load_matrix_module():
    # Importing the test module imports app.db, which builds an engine from DATABASE_URL; use a throwaway SQLite URL
    # (nothing is connected or written) unless the caller already chose one.
    os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    os.environ.setdefault("AUTH_SECRET", "report-only")
    path = API_ROOT / "tests" / "test_qa_matrix.py"
    sys.path.insert(0, str(API_ROOT))
    spec = importlib.util.spec_from_file_location("qa_matrix_for_report", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _classify(case: ET.Element) -> tuple[str, str]:
    for tag in ("failure", "error"):
        node = case.find(tag)
        if node is not None:
            msg = (node.get("message") or node.text or "").strip().splitlines()
            return "FAIL", (msg[0] if msg else "failed")
    node = case.find("skipped")
    if node is not None:
        reason = (node.get("message") or "").strip()
        reason = re.sub(r"^Skipped:\s*", "", reason)
        return ("BLOCKED" if "BLOCKED_EXTERNAL" in reason else "SKIPPED"), reason
    return "PASS", ""


def _docs(mod) -> dict[str, list[tuple[str, str, str]]]:
    """ID -> [(function name, tag, description)] taken from the test docstrings."""
    out: dict[str, list[tuple[str, str, str]]] = collections.defaultdict(list)
    for name in sorted(vars(mod)):
        m = ID_RE.match(name)
        fn = getattr(mod, name)
        if not m or not callable(fn):
            continue
        first = (fn.__doc__ or "").strip().splitlines()[0] if fn.__doc__ else ""
        tm = re.match(r"\[([A-Z-]+)\]\s*(.*)", first)
        out[m.group(1)].append((name, tm.group(1) if tm else "", tm.group(2) if tm else first))
    for items in out.values():  # executable (non NOT-RUN) descriptions first
        items.sort(key=lambda t: t[1] == "NOT-RUN")
    return out


def build(junit: Path, command: str) -> str:
    mod = _load_matrix_module()
    docs = _docs(mod)
    results: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for case in ET.parse(junit).getroot().iter("testcase"):
        if not case.get("classname", "").endswith("test_qa_matrix"):
            continue
        m = ID_RE.match(case.get("name", ""))
        if m:
            results[m.group(1)].append(_classify(case))

    rows, counts = [], collections.Counter()
    for sid, title in mod.SCENARIOS.items():
        items = results.get(sid)
        if not items:
            status, evidence = "SKIPPED", "not run (no result recorded)"
        else:
            kinds = [k for k, _ in items]
            if "FAIL" in kinds:
                status = "FAIL"
            elif "BLOCKED" in kinds:
                status = "BLOCKED"
            elif "SKIPPED" in kinds:
                status = "SKIPPED"
            else:
                status = "PASS"
            reasons = sorted({r for k, r in items if r})
            desc = docs[sid][0][2] if docs.get(sid) else ""
            if status == "PASS":
                evidence = desc
            elif status == "FAIL":
                evidence = "FAILED: " + "; ".join(reasons)[:200]
            elif len(items) > 1:
                n_pass = kinds.count("PASS")
                evidence = (
                    f"{n_pass}/{len(items)} items passed ({docs[sid][0][2]}) -> **skipped item:** {'; '.join(reasons)}"
                )
            elif desc and not desc.startswith("[NOT-RUN]") and docs[sid][0][1] != "NOT-RUN":
                evidence = f"{desc} -> **skipped:** {reasons[0] if reasons else ''}"
            else:
                evidence = reasons[0] if reasons else "skipped"
        counts[status] += 1
        tag = docs[sid][0][1] if docs.get(sid) else ""
        rows.append((sid, title, status, tag, evidence.replace("|", "\\|").replace("\n", " ")))

    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=API_ROOT, capture_output=True, text=True).stdout.strip()
    except Exception:
        commit = "unknown"
    total = sum(counts.values())
    lines = [
        "# VoxLoom AI — QA test matrix (120 scenarios)",
        "",
        f"Generated {date.today().isoformat()} from the JUnit result of `{command}` (commit `{commit}` + local working tree).",
        "Source of truth: `services/api/tests/test_qa_matrix.py` (one `test_<ID>_*` function per scenario). "
        "Spec: `docs/VoxLoom_AI_Cursor_QA_and_War_Room_Redesign_Prompt.md` §5.",
        "",
        f"**Totals ({total}):** PASS {counts['PASS']} · FAIL {counts['FAIL']} · SKIPPED {counts['SKIPPED']} · BLOCKED {counts['BLOCKED']}",
        "",
        "Status rules — nothing is PASS unless it was executed and asserted:",
        "- **PASS** — executed against the FastAPI TestClient/in-memory DB (or the seed/purge scripts) with real assertions.",
        "- **FAIL** — executed and an assertion failed (real defect or test bug; see QA_EVIDENCE.md).",
        "- **SKIPPED** — `NOT_IMPLEMENTED`: the feature does not exist yet (or no browser tooling). Where a safe fallback / honest error exists the test asserts it *before* skipping; the evidence column says so.",
        "- **BLOCKED** — `BLOCKED_EXTERNAL`: needs live credentials/approvals/accounts that are not available. Mock/fallback behaviour is asserted first; live verification is NOT claimed.",
        "",
        "Scope tags: `FULL` fully exercised · `API-ONLY` API-level equivalent of a UI/E2E scenario (no browser run) · "
        "`MOCK` mock-provider lifecycle only (never live verification) · `FIXTURE` seed/demo data · `DB-ONLY` database rows only · "
        "`FALLBACK` safe fallback/honest error asserted; headline capability absent.",
        "",
        "| ID | Scenario | Status | Scope | Evidence |",
        "|----|----------|--------|-------|----------|",
    ]
    for sid, title, status, tag, evidence in rows:
        lines.append(f"| {sid} | {title} | {status} | {tag or '-'} | {evidence} |")
    lines += [
        "",
        "## Extra checks outside the 120 IDs (`tests/test_qa_matrix_ui_contract.py`)",
        "- UI→API contract tests, per-provider contract (12 providers), `qa_verify_clean` checks and three *defect probes* "
        "(e-mail parsed as mention, idempotent retry returns foreign follow-ups, purge re-enables shared disabled-agent marker). "
        "See `docs/QA_EVIDENCE.md` for their results.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--junit", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--command", default="python -m pytest -q --tb=line")
    a = p.parse_args(argv)
    text = build(Path(a.junit), a.command)
    Path(a.out).write_text(text, encoding="utf-8")
    print(text.split("\n\n")[2])


if __name__ == "__main__":
    main()
