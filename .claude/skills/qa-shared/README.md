# Shared kit for the QA suites

This folder is not a skill (it has no `SKILL.md`). It holds the procedures, briefs, personas and scripts that the
`qa-*` skills share, so each rule has one copy. Each suite's `SKILL.md` lists which sections of these files it
follows, in which order.

Why the suites are separate (decided 2026-11-10): one run with nine testers and up to a dozen reviewers used a whole
5-hour allowance in ten minutes, before any agent finished. Each suite now starts **at most four agents**, so a run fits in
the allowance, and the user picks the kind of check they want.

| Skill | What it checks | Agents | Needs the scratch stack |
| --- | --- | --- | --- |
| `qa-uat-1of2` | User acceptance, core personas: naive, studio-pro, busy, ui-picky | 4 testers | yes (Marcus) |
| `qa-uat-2of2` | User acceptance, extended personas: a11y, travel, event, wild | 4 testers | yes (Samir) |
| `qa-security-pentest` | Black-box attack through the screens and API, plus the session's answers and resistance to stored instructions | 1 tester | yes (Marcus) |
| `qa-security-review` | Security code review of the attack surface | up to 4 reviewers | no |
| `qa-code-review-backend` | Code review of `backend`, plus the `setup` slice (dependencies, tooling) | up to 4 reviewers | no |
| `qa-code-review-frontend` | Code review of `frontend` | up to 4 reviewers | no |
| `qa-database-review` | Database review of the migrations, plus the old-database upgrade check | up to 3 reviewers | Postgres and API (Marcus) |
| `qa-resilience` | Scripted outages (frozen and restarted servers, offline) and a returning user's stale browser state | none | yes (Marcus, Rosalind) |

Two suites that need the scratch stack must not run at the same time: they use the same ports and container. Suites with
no stack (`qa-security-review` and the two `qa-code-review-*` suites) can run while another suite runs.

## Files

- `decisions.md`: decisions the user already made, shared by every suite. Read it first in every run.
- `stack.md`: start the throwaway stack, seed the test profiles, prepare and launch testers, clean up.
- `reviews.md`: work out what a review covers since the last review, and launch reviewers.
- `scripted-checks.md`: the four checks that use no tester agent (server failures, returning user, database upgrade, session
  answers).
- `verify-and-report.md`: check every finding in the code, write the run's report, and delete it once the fixes are in.
- `tester-brief.md`, `personas.md`: what each tester agent reads.
- `reviewer-brief.md`, `security-reviewer-brief.md`, `database-reviewer-brief.md`: what each reviewer agent reads.
- `reviewed-commits.txt`: the commit each review area was last reviewed at (written by the review suites; absent until the
  first review).
- `ignored-issues.md`: findings the owner decided are not issues. Testers and reviewers skip them. The only list kept
  between runs.
- `reports/`: the current run's report, deleted once its fixes are in. Ignored by git. The project's `todo/` folder is the
  owner's own and the suites never write there.
- `scripts/`: the seed, browser, fault-injection and check scripts.

## Names every procedure uses

Set these first in every run and use them in every command. `WORK` must be exported (`export WORK=...`) because
`scripts/api_control.sh` reads it:
- `WORK` = the session scratchpad directory from the system prompt (it is temporary, so nothing relies on it surviving).
- `KIT_DIR` = `$PWD/.claude/skills/qa-shared`, with the project root as the current folder.

Run every command from the project root. In zsh, never name a shell variable `path` (it is tied to `PATH` and hides `curl`).
The scratch stack uses Postgres 55432, API 8001, Vite 5174 (and 8002 during the upgrade check). The user's own stack is 5432,
8000, 5173: never touch it, never run `make dbrefresh`.
