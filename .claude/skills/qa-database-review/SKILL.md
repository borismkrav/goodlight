---
name: qa-database-review
description: >
    Database review of GoodLight: up to three AI reviewers read the SQL migrations changed since the last database review (migration rules, edited versioned scripts, data safety on existing rows, query cost measured on a throwaway database with 360 generated plans, missing constraints), and a script upgrades a database built from an old commit with the current migrations to catch lost rows and migrations that stop. The findings are checked against the code and written to a short report in the skill folder. Use when the user asks for a database or migration review, or an upgrade check. Starts up to 3 agents; run only on request.
argument-hint: "[optional: a folder to review in full, e.g. 'planner/functions'; 'upgrade only' for just the upgrade check; or a focus]"
disable-model-invocation: true
---

# Database review and upgrade check

Up to three reviewer agents, one per `database` slice, and the scripted upgrade check (no AI). No session cost. No application
code changes. "upgrade only" skips steps 2, 4 and 5, the reviewer parts of steps 7 and 8, and "Record what was reviewed".

The shared kit is `.claude/skills/qa-shared/`. Read its `README.md` (names, ports) and `decisions.md` first and
follow both. Then:

1. `stack.md` → "Start the stack", **no Vite** (the reviewers measure queries on the scratch database; the upgrade check
   needs the container).
2. `stack.md` → "Seed the test profiles": **Marcus** only (`BUSY_PERSON_ID`), so query cost is measured on realistic data.
3. `scripted-checks.md` → "Database upgrade": pick `<OLD_COMMIT>` now, because the reviewers' changed-scripts list uses
   the same commit when the area has no line.
4. `reviews.md` → "Work out what the review covers" for the `database` area, using "Database slices". Slice limit: **3**.
5. `reviews.md` → "Launch the reviewers" with the database brief and the scratch psql command.
6. While they work, run the upgrade script from step 3 (it uses its own `upgrade_check` database and port 8002, so it does
   not disturb the reviewers' read-only queries).
7. `verify-and-report.md` → "Verify reviewer findings" and, for the upgrade lines, "Verify tester and scripted findings".
8. `verify-and-report.md` → "Write the report" (`$KIT_DIR/reports/database-review-<date>.md`), then "Record what was
   reviewed" for the `database` area.
9. `stack.md` → "Clean up".
