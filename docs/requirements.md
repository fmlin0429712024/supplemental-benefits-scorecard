# Requirements — from a business meeting to an issue

Work enters the loop through two doors:

| Door | Source | Becomes |
|---|---|---|
| **Business** | workshops with leaders and SMEs | a drafted issue, label `from-business` |
| **Feedback** | QA findings, ops data checks | drafted issues, labels `from-qa`, `from-data` |

This page is about the first door.

```
workshop notes ─► Intake (Claude drafts) ─► issue: from-business, needs-triage ─► 👤 edit + `ready` ─► Claude builds ─► PR ─► 👤 merge ─► dev ─► QA ─► 👤 sign-off
```

- **The meeting stays human.** AI turns what was said into a buildable, testable request.
- **The draft follows our template** (`.github/ISSUE_TEMPLATE/new-source.yml`): Why · Source · KPIs · Data contract · Done when. Anything the notes leave open goes under *Open questions*, never guessed.
- **A human confirms.** The draft carries `needs-triage`. The lead edits it, then adds `ready`. From there it runs like any other issue.
- **Templates** for people writing issues by hand: Feature · Bug · New source system. Each requires *Done when*.

Run it: **Actions → Intake · notes → issue → Run workflow** (default: the call-center workshop).
Demo notes: `intake/notes/2026-12-call-center-workshop.md`, synthetic, asking to bring the contact-center source back with one card and three KPIs.
