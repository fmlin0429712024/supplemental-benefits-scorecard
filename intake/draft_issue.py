"""Intake: turn business workshop notes into a drafted GitHub issue, in our template's shape.

    python intake/draft_issue.py intake/notes/2026-12-call-center-workshop.md > draft.md

Claude reads the notes plus how this project already works (KPIs, data contracts) and drafts one issue:
title on the first line, then the body. A human confirms it before anything is built.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = ["docs/metrics.md", "docs/data-contracts.md", ".github/ISSUE_TEMPLATE/new-source.yml"]

PROMPT = """You turn business workshop notes into ONE GitHub issue for the team that builds an executive scorecard.

How the project works today (for context; reuse its words and patterns):
{context}

Workshop notes:
{notes}

Write the issue in the shape of the "New source system" template: sections ## Why, ## Source, ## KPIs,
## Data contract, ## Done when. Rules:
- Use only what the notes say or clearly imply. If something needed is missing, list it under "## Open questions".
- KPIs: name, formula in words, which card. Keep to what the business asked for.
- Data contract: plain-language promises, in the style of docs/data-contracts.md.
- Done when: checkable, including one UAT scenario (Given/When/Then) for the new card.
- Plain business English; no code.
Output: the issue TITLE on the first line (start it with "feat: "), then a blank line, then the body."""


def main(notes_path: str) -> None:
    context = "\n\n".join(f"--- {p} ---\n{(ROOT / p).read_text()}" for p in CONTEXT)
    body = {"model": os.environ.get("MODEL", "claude-sonnet-5-5"), "max_tokens": 3000,
            "messages": [{"role": "user", "content": PROMPT.format(context=context, notes=Path(notes_path).read_text())}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        print("".join(b.get("text", "") for b in json.load(r)["content"]).strip())


if __name__ == "__main__":
    main(sys.argv[1])
