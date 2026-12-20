"""Send a PR diff to Claude and print a short review in Markdown. Standard library only."""
import json
import os
import sys
import urllib.request

MAX_DIFF = 80_000  # characters; keeps cost and latency small

PROMPT = """You are reviewing a pull request for a small production project
(Python data pipeline, Next.js web app, Terraform on GCP, GitHub Actions).

PR title: {title}
PR description:
{body}

Review the diff below. Be brief and specific. Use exactly these sections:
### Summary
One or two sentences: what the change does.
### Risks
Bugs, security or data issues, breaking changes. Cite file and line. Write "None found" if none.
### Tests
What is tested, and what is missing.
### Verdict
One line: looks good / needs changes, and why.

Diff{cut}:
{diff}"""


def main(path: str) -> None:
    diff = open(path, encoding="utf-8", errors="replace").read()
    cut = f" (first {MAX_DIFF} of {len(diff)} characters)" if len(diff) > MAX_DIFF else ""
    prompt = PROMPT.format(title=os.environ.get("TITLE", ""), body=os.environ.get("BODY", "") or "(none)",
                           cut=cut, diff=diff[:MAX_DIFF])
    model = os.environ.get("MODEL", "claude-haiku-5-5")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({"model": model, "max_tokens": 1500,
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
