"""Plumbing for the pr-review skill: send the PR to Claude with the skill as instructions, print the review.
Standard library only. The review rules live in .claude/skills/pr-review/SKILL.md."""
import json
import os
import sys
import urllib.request
from pathlib import Path

MAX_DIFF = 80_000  # characters; keeps cost and latency small

SKILL = Path(__file__).resolve().parents[2] / ".claude/skills/pr-review/SKILL.md"


def skill_text() -> str:
    """The judgment lives in the skill; this script only carries it to the API and back."""
    text = SKILL.read_text(encoding="utf-8")
    return text.split("---", 2)[2].strip() if text.startswith("---") else text


def main(path: str) -> None:
    diff = open(path, encoding="utf-8", errors="replace").read()
    cut = f" (first {MAX_DIFF} of {len(diff)} characters)" if len(diff) > MAX_DIFF else ""
    prompt = (f"PR title: {os.environ.get('TITLE', '')}\nPR description:\n{os.environ.get('BODY', '') or '(none)'}\n\n"
              f"Diff{cut}:\n{diff[:MAX_DIFF]}")
    model = os.environ.get("MODEL", "claude-haiku-5-5")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({"model": model, "max_tokens": 3000, "system": skill_text(),
                         "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        res = json.load(r)
    text = "".join(b.get("text", "") for b in res["content"])
    u = res.get("usage", {})
    print(f"## 🤖 AI review ({model})\n\n{text}\n\n---\n"
          f"<sub>Advisory only — a human approves the merge. Tokens: {u.get('input_tokens')} in / "
          f"{u.get('output_tokens')} out. Re-run: remove and re-add the <code>claude-review</code> label.</sub>")


if __name__ == "__main__":
    main(sys.argv[1])
