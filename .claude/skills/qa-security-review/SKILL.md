---
name: qa-security-review
description: >
    Security code review of GoodLight: up to four AI reviewers read the attack surface (routes and ownership checks, the AI assistant and its tools, file uploads and outbound fetches, frontend output) changed since the last security review, looking for injection, unescaped output, missing ownership checks and leaked secrets. Needs no running app. The findings are checked against the code and written to a short report in the skill folder. Use when the user asks for a security review or security code review. Starts up to 4 agents; run only on request. For a test of the running app, use qa-security-pentest.
argument-hint: "[optional: 'full' to review the whole surface, or a slice name: routes, assistant, files, frontend; or a focus]"
disable-model-invocation: true
---

# Security code review

Up to four reviewer agents, one per slice of the attack surface. No scratch stack, no Docker, no session cost. The test of the
running app is a separate suite, `qa-security-pentest`. No application code changes.

The shared kit is `.claude/skills/qa-shared/`. Read its `README.md` (names) and `decisions.md` first and follow
both. Then:

1. `reviews.md` → "Work out what the review covers" for the `security` area, using "Security slices". Slice limit: **4**.
2. `reviews.md` → "Launch the reviewers" with the security brief.
3. `verify-and-report.md` → "Verify reviewer findings". A finding you want to confirm by sending a request needs the
   scratch stack, which this suite does not start: mark it **not verified** and name `qa-security-pentest` as the
   way to confirm it.
4. `verify-and-report.md` → "Write the report" (`$KIT_DIR/reports/security-review-<date>.md`), then "Record what was
   reviewed" for the `security` area.
5. `git status --short` must show no change except `reviewed-commits.txt`. A reviewer that left any other change
   is a bug in this run: tell the user and do not commit.
