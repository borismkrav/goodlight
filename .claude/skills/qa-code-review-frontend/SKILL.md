---
name: qa-code-review-frontend
description: >
    Code review of the GoodLight frontend: up to four AI reviewers read the React and TypeScript frontend changed since its last review for broken project rules (type scale, theme tokens, layout grid, API data), needless complexity, repeated code and bugs. Needs no running app. The findings are checked against the code and written to a short report in the skill folder. Use when the user asks for a frontend code review. Starts up to 4 agents; run only on request.
argument-hint: "[optional: a folder to review in full, e.g. 'frontend/src/components'; or a focus]"
disable-model-invocation: true
---

# Code review: frontend

Up to four reviewer agents, one per `frontend` slice. No scratch stack, no Docker, no session cost. The backend and setup review
is `qa-code-review-backend`. No application code changes.

The shared kit is `.claude/skills/qa-shared/`. Read its `README.md` (names) and `decisions.md` first and follow
both. Then:

1. `reviews.md` → "Work out what the review covers" for the `frontend` area. Slice limit: **4**.
2. `reviews.md` → "Launch the reviewers" with the code brief.
3. `verify-and-report.md` → "Verify reviewer findings".
4. `verify-and-report.md` → "Write the report" (`$KIT_DIR/reports/code-review-frontend-<date>.md`), then "Record what was
   reviewed" for the `frontend` area.
5. `git status --short` must show no change except `reviewed-commits.txt`. A reviewer that left any other change
   is a bug in this run: tell the user and do not commit.
