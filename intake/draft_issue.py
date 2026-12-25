"""Intake: turn business workshop notes into a drafted GitHub issue, in our template's shape.

    python intake/draft_issue.py intake/notes/2026-12-call-center-workshop.md > draft.md

Plumbing for the issue-drafter skill (.claude/skills/issue-drafter). Claude reads the notes plus how this project
already works (KPIs, data contracts) and drafts one issue:
title on the first line, then the body. A human confirms it before anything is built.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = ["docs/metrics.md", "docs/data-contracts.md", ".github/ISSUE_TEMPLATE/new-source.yml"]

def skill_text(name: str) -> str:
    """The judgment lives in .claude/skills/<name>/SKILL.md; this script only carries it to the API."""
    text = (ROOT / ".claude/skills" / name / "SKILL.md").read_text(encoding="utf-8")
    return text.split("---", 2)[2].strip() if text.startswith("---") else text


def main(notes_path: str) -> None:
    context = "\n\n".join(f"--- {p} ---\n{(ROOT / p).read_text()}" for p in CONTEXT)
    body = {"model": os.environ.get("MODEL", "claude-sonnet-5-5"), "max_tokens": 3000,
            "system": skill_text("issue-drafter"),
            "messages": [{"role": "user", "content": f"How the project works today:\n{context}\n\nWorkshop notes:\n{Path(notes_path).read_text()}"}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        print("".join(b.get("text", "") for b in json.load(r)["content"]).strip())


if __name__ == "__main__":
    main(sys.argv[1])
