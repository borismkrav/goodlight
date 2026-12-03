# Issues to ignore

Findings the owner decided are not problems. Every tester and reviewer reads this list and does not report anything on it,
and the verify step drops a finding that matches an entry. This is the only list the QA suites keep between runs.

Add an entry only when the owner says a finding is not an issue. One line each: what the finding is, enough to recognise it
again, and the date. Remove an entry when the owner changes their mind.

<!-- Example: - Two location searches can run at once in the same session (the Scout button opens a new session each time). 2026-11-10 -->
- The onboarding background (`ConstellationCanvas`) keeps moving with "reduce motion" on: the owner judged it not important to fix. 2026-11-12
