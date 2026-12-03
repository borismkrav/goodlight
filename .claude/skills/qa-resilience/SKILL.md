---
name: qa-resilience
description: >
    Resilience test of GoodLight with scripts and no AI testers: on a throwaway database it freezes and restarts the API and the database while a browser uses the app, drops the network, and checks a returning user whose browser still holds stale state (deleted profile, deleted plan, removed tab, broken saved session). The results are checked against the code and written to a short report in the skill folder. Use when the user asks for outage, failure, recovery or resilience testing. Starts no agents and has no session cost; about 5 minutes.
argument-hint: "[optional: 'outages only' or 'returning user only']"
disable-model-invocation: true
---

# Resilience: server outages and a returning user

Two scripted checks, no tester agents, no session cost. The per-browser failures (a failed save, two tabs, a failed session
reply) are tested by each tester in the `qa-uat-*` suites. No application code changes.

The shared kit is `.claude/skills/qa-shared/`. Read its `README.md` (names, ports) and `decisions.md` first and
follow both. Then:

1. `stack.md` → "Start the stack" (with Vite).
2. `stack.md` → "Seed the test profiles": **Marcus** (`BUSY_PERSON_ID`) for the outages and **Rosalind**
   (`RETURNING_PERSON_ID`) for the returning user. Skip the one the user's request leaves out.
3. `stack.md` → "Prepare the testers", steps 1 and 2 only (install the browser tools, smoke test with `BUSY_PERSON_ID`).
4. `scripted-checks.md` → "Server failures".
5. `scripted-checks.md` → "Returning user".
6. `verify-and-report.md` → "Verify tester and scripted findings", then "Write the report"
   (`$KIT_DIR/reports/resilience-<date>.md`).
7. `stack.md` → "Clean up".
