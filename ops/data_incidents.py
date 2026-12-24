"""Turn one delivery's data-contract results into GitHub issues, so nobody has to chase anyone.

    python ops/data_incidents.py --audits audits.json --set delivery-20261228 --repo owner/name

For every promise in every source contract:
  broken, no open issue   -> open one, assigned to the source OWNER (label from-data), with the evidence
  broken, issue open      -> comment "still broken"; on the 2nd broken delivery, ESCALATE: label `escalated`
                             and notify the business contact (the moment a meeting is actually needed)
  kept,   issue open      -> comment "fixed by <delivery>" and close it

Contract checks are deterministic rules, not AI judgment, so issues are opened directly: no triage step.
Prints a source-health table (Markdown) for the run summary.
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request

from scorecard.sources import CONTRACTS

API = "https://api.github.com"
ESCALATE_AFTER = 2      # broken deliveries in a row before the business contact is pulled in
NAMES = {"eligibility": "Eligibility", "card_processor": "Card processor", "rewards": "Rewards",
         "contact_center": "Contact center"}


def gh(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(f"{API}{path}", method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r) if r.status != 204 else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audits", required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--repo", required=True)
    a = ap.parse_args()
    results = [r for r in json.load(open(a.audits)) if r["check"].startswith("contract:")]
    open_issues = gh("GET", f"/repos/{a.repo}/issues?state=open&labels=from-data&per_page=100")
    rows = ["| Source | Promise | This delivery | Action |", "|---|---|---|---|"]
    for r in results:
        _, system, pid = r["check"].split(":")
        c, src = CONTRACTS[system], NAMES.get(system, system)
        marker = f"<!-- {r['check']} -->"
        issue = next((i for i in open_issues if marker in (i.get("body") or "")), None)
        if not r["passed"]:
            if issue is None:
                new = gh("POST", f"/repos/{a.repo}/issues", {
                    "title": f"data: {src} broke its promise: {r['promise'].rstrip('.').lower()}",
                    "labels": ["from-data"], "assignees": [c["owner"]] if c["owner"] else [],
                    "body": (f"{marker}\n## A delivery broke its data contract\n"
                             f"**Source:** {src}  \n**Promise:** {r['promise']}  \n**Delivery:** `{a.set}`\n\n"
                             f"**What arrived:** {r['detail']}\n\n"
                             f"The delivery was **blocked**; the live report still shows the last good data.\n\n"
                             f"## What to do\n**@{c['owner']}** (source owner): re-send a delivery that keeps the promise. "
                             f"This issue closes itself when one arrives.\n\n"
                             f"If it is still broken after {ESCALATE_AFTER} deliveries, it is escalated to the business "
                             f"contact.\n")})
                action = f"opened #{new['number']} → @{c['owner']}"
            else:
                comments = gh("GET", f"/repos/{a.repo}/issues/{issue['number']}/comments?per_page=100")
                broken = 1 + sum("Still broken" in (x["body"] or "") for x in comments) + 1
                gh("POST", f"/repos/{a.repo}/issues/{issue['number']}/comments",
                   {"body": f"Still broken in delivery `{a.set}`: {r['detail']} (broken deliveries in a row: {broken})"})
                action = f"#{issue['number']} still broken ({broken}×)"
                labels = {l["name"] if isinstance(l, dict) else l for l in issue["labels"]}
                if broken >= ESCALATE_AFTER and "escalated" not in labels:
                    gh("POST", f"/repos/{a.repo}/issues/{issue['number']}/labels", {"labels": ["escalated"]})
                    gh("POST", f"/repos/{a.repo}/issues/{issue['number']}/comments", {"body": (
                        f"**Escalated** to @{c['business_contact']} (business contact): this promise has been broken "
                        f"in {broken} deliveries in a row. Please coordinate with the source owner.")})
                    action += ", escalated"
            rows.append(f"| {src} | {r['promise']} | ❌ {r['detail']} | {action} |")
        else:
            action = "—"
            if issue is not None:
                gh("POST", f"/repos/{a.repo}/issues/{issue['number']}/comments",
                   {"body": f"Fixed: delivery `{a.set}` kept this promise ({r['detail']}). Closing."})
                gh("PATCH", f"/repos/{a.repo}/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
                action = f"closed #{issue['number']} (fixed)"
            rows.append(f"| {src} | {r['promise']} | ✅ {r['detail']} | {action} |")
    print(f"### Source health · delivery `{a.set}`\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
