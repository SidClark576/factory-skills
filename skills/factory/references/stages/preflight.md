# 1b PREFLIGHT

Warm-up (started at SPEC): read the tail of `factory/jobs/<id>/warmup.log`. Still running → go on (the builder waits for it). `exit` not 0, or Docker not running →
every AC that needs those services is NOT READY (e.g. "start Docker Desktop"), asked about below before any build. Once it has
exited, `F snapshot` must still equal `start_tree`; if not, the warm-up wrote tracked files (e.g. a lockfile): show
`git status --short` and ask before building, or those edits land in the job's diff.
For each AC in `## Verification plan`, check cheaply, without agents, that its `needs` can be met here:

- `test`/`command`: the check command runs (baseline.md shows it).
- `browser`: the dev server answers, and if the screen needs sign-in then project.md's
  `Auth for local checks` is `local`/`test-project` and `Test login` exists. If auth
  is `hosted`, the AC is NOT READY without trying a login.
- data needs (seeded rows, fixtures) are present locally.
Write `preflight.md` (one line per AC: ready / human / NOT READY + why). Any NOT READY → ask
the user: **fix the environment** (they fix, you re-run; for hosted auth this means
a local Supabase or a test project and an updated project.md), **mark those ACs
`human`** (hand checks at the end; add to `human_checks`; reviewers don't block on them, and they no longer count as
`browser` ACs; usually the right choice for hosted auth), or **stop**. Then rewrite each of those lines to `ready` or `human`,
or `next` asks again. **Why:** job 001 learned at round 4 that its login could never work.
