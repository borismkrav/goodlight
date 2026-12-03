---
name: qa-uat-1of2
description: >
    User acceptance test of GoodLight, part 1 of 2 (core personas): four AI testers use the app in a browser on a throwaway database as a first-time user (naive), a studio professional (studio-pro), a photographer with 14 months of bookings (busy) and a picky UI designer (ui-picky). Each also injects failures in their own browser and re-checks problems fixed earlier. The findings are checked against the code and written to a short report in the skill folder. Use when the user asks for user testing, UAT or QA of the core personas. Starts 4 agents and up to US$16 of session; run only on request.
argument-hint: "[optional: persona names to run only those, e.g. 'busy and naive'; or a focus such as 'the new gear screen']"
disable-model-invocation: true
---

# User acceptance test, part 1 of 2: core personas

Four tester agents (`naive`, `studio-pro`, `busy`, `ui-picky`), each up to US$4 of real AI session (US$16 in all), on top of
the agents' own model cost. Part 2 is `qa-uat-2of2`. No application code changes.

The shared kit is `.claude/skills/qa-shared/`. Read its `README.md` (names, ports) and `decisions.md` first and
follow both. Then:

1. `stack.md` → "Start the stack" (with Vite).
2. `stack.md` → "Seed the test profiles": **Marcus** only (`BUSY_PERSON_ID`), for the `busy` persona.
3. `stack.md` → "Prepare the testers" (smoke test with `BUSY_PERSON_ID`).
4. `stack.md` → "Launch the testers" with personas 1 to 4 of `personas.md` (or the user's subset).
5. `verify-and-report.md` → "Verify tester and scripted findings", then "Write the report"
   (`$KIT_DIR/reports/uat-1of2-<date>.md`).
6. `stack.md` → "Clean up".
