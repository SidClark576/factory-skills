# 2b CHECKPOINT (`ui: true`, the first build only)

Don't start reviewers yet. **You** look, not the user: agent-browser on the dev URL (board `dev_server`) at each `Device widths:` width (signed in
with `Test login`, or on staging where project.md allows it), exercise the changed screens against the spec, save
`rounds/<n>/shots/checkpoint-*.png`, and write what you saw in `rounds/<n>/human.md`. Looks right → `checkpoint=true`; wrong →
`F round-new <id> quick` with your note; can't reach the screens → ask the user (look yourself, or skip to the reviewers).
**Why:** in job 001 three rounds of full reviews were spent before anyone saw the design; and in one app's jobs 009-025
this check, run by the orchestrator, caught most of the real bugs (a 500 on save, an import that reset PAR) before review.
The user reviews everything once, at the end.
