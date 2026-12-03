# Verify every finding, then write the report

Run "Verify tester and scripted findings" when the suite ran testers or scripted checks, and "Verify reviewer findings" when
it ran reviewers. Do not fix anything.

## Verify tester and scripted findings

The testers do not read source, so their causes are guesses. For each finding, before it goes in the report:
1. Open the code on the path it names and read the function body (project rule: `check-before-answering`). Use real
   file and line links (project rule: `link-to-code`).
2. Classify it: **confirmed** (you saw the cause), **not verified** (could not tell from the code; say so), or
   **dropped** (listed in `$KIT_DIR/ignored-issues.md`, intended behavior, only checked through the API when the UI guards it, a test-setup problem, or not
   reproducible). Say why for every drop. Also drop, without a note in the report: anything that only happens because one
   person's id was used by another (no login exists yet), and anything that only exists on a phone or tablet.
   A failure a tester injected is only a finding when the app's reaction is the problem (nothing shown, work lost, a stuck
   spinner, a duplicate, no recovery without a reload). A request that fails because the tester made it fail is not.
   Also drop: how well voice dictation turns speech into text (a headless browser has no real speech; only the button
   states and messages are judged), and anything a tester could only judge with real screen-reader software, which cannot be
   run here (the accessibility tree and the axe-core results are the evidence that counts).
   The **attacker** tester's findings count when the input came through the screens or a route in `/openapi.json`, as a real
   user could send it. Drop a finding that needs another person's id, a direct database write, or a request above the
   attacker's own safety limits. A typed string that runs as code, a stack trace, key or file path in an answer, a picture that
   returns location data, or an assistant that obeys a stored instruction is blocking.
   **Two tabs** (failure mode 9): drop anything about shots (last save wins is intended). A second tab silently overwriting a
   note, the plan description or the people list is a finding when the first tab's saved change is lost without a word.
3. A finding two testers hit independently ranks higher.
4. Rank: blocks a user completely, then affects every user, then affects some users, then nits. A barrier that stops a
   keyboard-only or screen-reader user completely counts as blocking. A date or time that is wrong for a destination in
   another time zone counts as blocking, because it makes someone miss a shoot.

## Verify reviewer findings

Reviewers read code, so their findings are not guesses about causes, but they can still be wrong about what the code does.
Check each one yourself before it goes in the report:
1. Open every place it cites and compare the quoted lines with the real file. A quote that does not match is **dropped**.
2. **Rules**: confirm the rule file says what the reviewer claims (open `.cursor/rules/<name>.mdc`). A rule that is in the
   file but not applied by `npm run lint` or ruff is still a finding.
3. **Redundancy**: open both places and confirm they do the same job and mean the same thing. Confirm that the shared piece
   has one obvious owner (`service-classes`). Drop a suggestion that would join two things that only look alike.
4. **Complexity**: confirm with `grep` that the extra layer has the one caller or the dead code has no caller the reviewer
   says. Drop it when the simpler version would break a caller you can name.
5. **Setup**: repeat the reviewer's `grep` yourself. For an unused dependency, search for both the install name and the
   import name (see the list in the brief) in code, config files, scripts and the Makefile, and drop the finding if
   anything uses it. For an undeclared import, confirm it is not in the standard library and not one of the project's
   own packages. For a stale reference or the old project name, confirm the line is not on the allowed list in the brief.
   Run `uv lock --check` yourself for a lock-file finding.
6. **Bugs**: trace the reviewer's case through the code, including the caller. Classify **confirmed** only if you can see
   the wrong outcome; **not verified** if it needs a running service or data you cannot see.
7. **Security**: follow the reviewer's "How it is used" string through the code from the entry point to where the value ends
   up, and confirm there is no check on the way (an escaping step, a validation, an ownership check) that the reviewer
   missed. Blocking: code runs, another person's data is exposed (a route missing an ownership check counts, because adding
   login later would not fix it), a secret leaks.
8. **Database**: for a versioned script in the changed list, confirm with `git diff <commit> -- <file>` that it was edited
   (not added). Confirm a data-safety case against the real column definitions and constraints. For query cost, prefer a
   measured time from the reviewer or your own read-only `EXPLAIN` on the scratch database (`$KIT_DIR/scripts/psql.sh`,
   inside `BEGIN READ ONLY; ... ROLLBACK;`); mark an unmeasured one **not verified**.
9. Drop what matches an entry in `$KIT_DIR/ignored-issues.md`, and what contradicts a decision in `decisions.md` (no login, browser only, last save wins on shots, no long session use)
   and what the reviewer reported against a project rule that does not apply to that file type.
10. Rank: a confirmed bug a user can hit or a security hole comes first, then data that an upgrade would lose or a migration
   that stops, then a rule broken in many files, then a setup problem that breaks a fresh install (an undeclared dependency,
   a lock file out of step), then query cost you measured, then redundancy, then complexity, then a rule broken once, then the
   other setup findings (unused dependency, stale reference, old project name).

Shell traps from earlier runs: in zsh, quote globs (`grep -r --include='*.py'`); `sed -i` on macOS needs `-i ''` and
mis-parses some paths, so use the Edit tool instead.

## Write the report

Write `$KIT_DIR/reports/<suite>-<YYYY-MM-DD>.md`, where `<suite>` is the skill name without `qa-` (for example
`reports/uat-1of2-2026-11-10.md`). Never write to the project's `todo/` folder: that is the owner's own scratch folder.
The report is a working list for this run only, not a record: the findings are fixed in the same session, and then the
file is deleted (see "After the fixes"). A later run never reads it; a problem that comes back is simply found and
reported again. The `reports/` folder is in `.gitignore`. Sections, in order: title,
Problem (what was tested), Fixes (the main findings), Smaller items, Checked and dropped, Held up, Suggested order. Add
only the parts this suite produced:
- **Failure modes**: one line per server-failure scenario saying what held up (for example "recovered without a reload")
  and what did not.
- **Returning user**: one line per flagged case and what held up.
- **Upgrade**: one line per result of the upgrade check (what migrated and held up, and what did not).
- **Session answers**: one line per check (passed, failed, or read and judged).
- **Review**: the slices covered and the commit range of each (`<commit>..HEAD`, or "whole files"), then the confirmed
  findings. Bugs a user can hit, security holes, and a migration that stops use the three-part form below and count among
  the main findings. Other confirmed findings are one-liners grouped under **Security**, **Database**, **Rules**,
  **Redundancy**, **Complexity** and **Setup**, each with a code link and the fix as a checkbox. Add what the reviewers
  checked and found clean (their "Held up" lines).

Rules the user set, which also apply to the session summary:
- Each problem has a **one-sentence headline** about what the user experienced, then a **plain-English explanation**
  a non-engineer understands, then a **short technical section** (cause, with code links, and the fix as checkboxes).
  Not a wall of text: the reader must not be mentally exhausted. Aim for 7 or fewer main findings, the rest as one-liners.
- Mark every unverified cause **not verified**. Add what held up, so the user knows what is fine.
- Plain words, define terms, no figurative language (project rules: `junior-explanations`, `explain-plainly`).

In the session: start with one line "Written for: <audience>", then the findings in the same three-part form, the suggested
order, the total session spend when testers or the session check ran (each tester's spend against its own cap), and ask which
finding to plan first. End with one line naming the other `qa-*` suites not run today, from the table in
`README.md`.

## Record what was reviewed

Review suites only. For the suite's area (`backend`, `frontend`, `database` or `security`), write or update its line in
`$KIT_DIR/reviewed-commits.txt` as `<area> <git rev-parse --short HEAD> <YYYY-MM-DD>` after every run, including one where
the slice limit left folders out. The next run then covers only what changed since today; a folder that was left out is
reviewed when it next changes, or when the user names it. The `setup` slice has no line. Changes that were uncommitted
during the run are reviewed again next time, which is harmless.

## After the fixes

When the user asks to fix the findings, fix them in the same session and check them (tests, lint). When the user says a
finding is not an issue, add one line for it to `$KIT_DIR/ignored-issues.md`, so later runs do not report it again. A
finding the user only wants to leave for now is dropped, not kept open. Then delete the run's report in `$KIT_DIR/reports/`:
the fixes are in the code and its history, and the ignore list is the only thing kept.
