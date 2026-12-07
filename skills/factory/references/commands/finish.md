**/factory finish <id>.** For a job whose latest round is `quick` (or any job the
user wants reviewed now). Refuse when nothing changed since the last full review (no quick round, delta empty). Refuse for a
shipped, failed or cancelled job. Take the lock. `F round-new <id> final` (reviews start `pending`; no builder runs).
`F build-done <id>` sets its tree (it equals the latest round's tree) and writes the patches. Run REVIEW once: reviewers get
`target: diff.patch` (the whole job), `delta:` = everything since the last full
review, `build:` = the newest build.md, and `prev:` = the last full-review round
folder, so they judge all the quick rounds together. Then the normal flow: fix
rounds if CHANGES, slopcheck gate, the slow suites (`F gate` first, `F slow` beside the reviewers; stages/gate.md), APPROVE, REPORT.
