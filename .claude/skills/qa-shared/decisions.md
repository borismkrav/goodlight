# Decisions already made by the user

Every QA suite follows these. Do not ask again unless the user's request changes them.

## All suites
- **At most four agents per suite run** (user, 2026-11-10). One run that started nine testers and the reviewers together
  used the whole 5-hour allowance in ten minutes. Never combine suites into one run, and never add agents beyond the
  suite's own list. If a suite would need more (a review whose changes need more slices), ask the user which part to cover
  now; the rest runs in a later run.
- Output is a report only. No application code changes until the user asks for the fixes.
- **No backlog between runs** (user, 2026-11-10). Each run is find, report, fix, done. Everything QA keeps lives in the
  skill folder. The report goes in `$KIT_DIR/reports/` and is deleted once the fixes are in; no later run reads an old
  report, and a problem that comes back is simply found and reported again. The only things kept are
  `ignored-issues.md` (findings the owner says are not issues) and `reviewed-commits.txt`. A review that covered only part
  of an area still records its commit; the parts left out are not tracked. Never write to the project's `todo/` folder.
- **Browser only.** The phone and tablet versions do not exist yet, so nobody tests touch input, phone or tablet
  behaviour, or other browsers' engines (Chrome only). Revisit when those versions ship.
- **Narrow desktop windows stay in the test** (user, 2026-10-30). A person can shrink a desktop browser window, so the
  testers still use narrow windows (down to 375 px wide) with a mouse and keyboard. Judge them as a squeezed desktop page,
  not as a phone app.
- **No authentication yet.** The app trusts the `X-Person-Id` header, so using another person's id working is expected.
  Testers must not report it and must not try it. Revisit when login is added.
- **Long, busy use is deliberately not covered** (user, 2026-10-30): no 50-message session and no many-users-at-once load.
  Do not add them or list them as gaps.
- **Last save wins on shots**: two tabs overwriting the same shot is intended.

## Testers (the `uat` suites and `security-pentest`)
- The testers use the real AI session, capped at **US$4 each**, lower for some personas (a11y US$1, event and attacker US$2,
  travel and wild US$3, set in `personas.md`; the lower number wins). Each suite says its total cap: say it to the user
  before launching, on top of the model cost of the agents themselves.
- All testers of one run share one API, like real users would.
- Tester agents run as `model: "sonnet"`, `effort: "medium"`, in the background, all of the suite's testers in one message.
- The personas (decided 2026-10-30, attacker added 2026-11-08): core (naive, studio-pro, busy, ui-picky), extended
  (a11y, travel, event, wild) and the attacker. The user may name a subset of a suite's personas; run only those.
- **Failures are part of the test** (decided 2026-10-30). Every tester injects failures in their own browser with
  `scripts/faults.mjs`. A tester never stops a server: they share one API. Server outages are the
  `qa-resilience` suite.
- **Generated data, never copies.** The busy photographer's plans are invented by `scripts/seed_busy_photographer.py`.
  No plan may repeat another's name, request, description or shot list, and the seed refuses to write otherwise.

## Reviewers (the `review` suites)
- **Reviewers are not personas** (decided 2026-11-08). They do not simulate a user: they read code. Each kind has its own
  brief in `$KIT_DIR`:
  - **code** (`reviewer-brief.md`): project rules followed, no needless complexity, repeated code that should be shared,
    bugs, and project setup (added 2026-11-09 after the uv switch and the rename to GoodLight): unused or undeclared
    dependencies, a lock file out of step, stale `pip` or `requirements.txt` references, leftover files, the old project
    name, README or Compose text that no longer matches the files.
  - **security** (`security-reviewer-brief.md`): injection, unescaped output, uploads and outbound fetches, the AI
    assistant's tools reading stored text, missing ownership checks, leaked secrets.
  - **database** (`database-reviewer-brief.md`): migration rules, versioned scripts that were edited, data safety on
    existing rows, query cost, missing constraints.
- Reviewers run as `model: "sonnet"`, `effort: "high"` (switch to `model: "opus"` only if the user wants deeper reviews
  and accepts the cost). They are read-only: no server, no tests, no writes. Only the database reviewer may query the
  scratch database, and only in a read-only transaction.
- **What a review covers**: by default only the code that changed since that area was last reviewed
  (`reviewed-commits.txt`). An area that was never reviewed is not reviewed in full unless the user says so. The security
  surface is the exception: about 20,000 lines, so show its size and recommend reviewing it in full the first time. Test
  files are reviewed only when they changed or the user asks.
