---
name: qa-code-review-backend
description: >
    Code review of the GoodLight backend and project setup: up to three AI reviewers read the Python backend changed since its last review for broken project rules, needless complexity, repeated code and bugs, and one more reviews the setup files (dependencies, lock files, Makefile, Compose, READMEs). Needs no running app. The findings are checked against the code and written to a short report in the skill folder. Use when the user asks for a backend code review or a dependency and setup check. Starts up to 4 agents; run only on request.
argument-hint: "[optional: a folder to review in full, e.g. 'backend/plan'; or a focus]"
disable-model-invocation: true
---

# Code review: backend and setup

Up to four reviewer agents: up to three `backend` slices and the `setup` slice. No scratch stack, no Docker, no session cost.
The frontend review is `qa-code-review-frontend`. No application code changes.

The shared kit is `.claude/skills/qa-shared/`. Read its `README.md` (names) and `decisions.md` first and follow
both. Then:

1. `reviews.md` → "Work out what the review covers" for the `backend` area, plus "The setup slice". Slice limit: **4**
   (so at most three `backend` slices). When `backend` has no changes, the `setup` slice still runs alone.
2. `reviews.md` → "Launch the reviewers" with the code brief.
3. `verify-and-report.md` → "Verify reviewer findings".
4. `verify-and-report.md` → "Write the report" (`$KIT_DIR/reports/code-review-backend-<date>.md`), then "Record what was
   reviewed" for the `backend` area.
5. `git status --short` must show no change except `reviewed-commits.txt`. A reviewer that left any other change
   is a bug in this run: tell the user and do not commit.
