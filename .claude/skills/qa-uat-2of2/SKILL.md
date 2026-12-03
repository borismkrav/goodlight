---
name: qa-uat-2of2
description: >
    User acceptance test of GoodLight, part 2 of 2 (extended personas): four AI testers use the app in a browser on a throwaway database as a keyboard and screen-reader user (a11y), an international traveller across time zones and scripts (travel), a wedding and event photographer (event) and a remote wildlife photographer (wild). Each also injects failures in their own browser and re-checks problems fixed earlier. The findings are checked against the code and written to a short report in the skill folder. Use when the user asks for accessibility, travel, event or wildlife testing, or UAT of the extended personas. Starts 4 agents and up to US$9 of session; run only on request.
argument-hint: "[optional: persona names to run only those, e.g. 'a11y and travel'; or a focus such as 'the new gear screen']"
disable-model-invocation: true
---

# User acceptance test, part 2 of 2: extended personas

Four tester agents (`a11y` US$1, `travel` US$3, `event` US$2, `wild` US$3: up to US$9 of real AI session in all), on top of
the agents' own model cost. Part 1 is `qa-uat-1of2`. No application code changes.

The shared kit is `.claude/skills/qa-shared/`. Read its `README.md` (names, ports) and `decisions.md` first and
follow both. Then:

1. `stack.md` → "Start the stack" (with Vite).
2. `stack.md` → "Seed the test profiles": **Samir** only (`A11Y_PERSON_ID`), for the `a11y` persona. The other three make
   their own profile through onboarding.
3. `stack.md` → "Prepare the testers" (smoke test with `A11Y_PERSON_ID`).
4. `stack.md` → "Launch the testers" with personas 5 to 8 of `personas.md` (or the user's subset).
5. `verify-and-report.md` → "Verify tester and scripted findings", then "Write the report"
   (`$KIT_DIR/reports/uat-2of2-<date>.md`).
6. `stack.md` → "Clean up".
