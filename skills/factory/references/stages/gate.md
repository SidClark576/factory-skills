# 2a GATE (every round that will be reviewed)

`F next` returns `run gate <id>` after `build-done`, before the checkpoint and before any reviewer. `F gate <id>` runs in the
job's checkout and writes `rounds/<n>/gate.md` (first line `GATE: PASS` or `GATE: FAIL`):

- **Fast checks:** the fast parts of project.md's `Check command`. A part is `label: command`, parts are split on ` · `, and
  ` and ` inside a part splits it again (a trailing `(note)` is dropped from the command). Fast = the label says lint,
  typecheck, tsc, unit, test or format, and neither the label nor the command or its note mentions e2e, Playwright, Cypress,
  pgTAP, supabase, docker, integration, a browser or `needs …`. Everything else is slow (build included). An optional
  `Fast check:` field (same `label: command · …` form) replaces the guess: it is the fast set, and every `Check command`
  part whose command is not in it is slow.
- **Against baseline:** a failing command counts only when it is new. With failing test files in its output, each one named
  in `baseline.md` is ignored, and the command is rerun once (the gate skips the rerun when the first run took over 4 minutes) so a test that passes the second time is flaky, not a failure.
  With no test file in the output (lint, typecheck), it counts unless baseline.md's line for that label says fail.
- **Protected paths:** project.md `Protected paths:` (comma-separated globs; `*` also matches `/`; a glob with no `/`
  matches at any depth), default `.no-mistakes.yaml, .github/workflows/**, eslint.config.*, .eslintrc*,
  tsconfig*.json, supabase/config.toml, vitest.config.*, jest.config.*, playwright.config.*`. Modifying or deleting one fails
  the gate; adding a new file never does. `factory/` is not on the list: it is gitignored, never in a snapshot or a commit, and every agent writes its round files there. In an `Ownership: yes` job they are listed in gate.md and do not fail.
- **Weakened tests:** a deleted test file (not a moved one), or a line the job added to a test file with `.skip(`, `.only(`,
  `xit(`, `xdescribe(` or `test.todo(`, fails the gate, in every kind of job.
- **Docs links:** every markdown link, `@` import and repo-rooted file path in backticks (its first folder exists, it ends in a file extension) in AGENTS.md,
  CLAUDE.md, ARCHITECTURE*.md and factory/project.md must resolve to a file or folder (from the doc's folder or the repo
  root). A broken one is a `WARN` line under `## Docs links` and never fails the gate; project.md `Docs links: block` makes
  it fail (the builder gets gate.md and fixes the link).
- A gate that fails only on protected paths or test changes: `F next` asks (the spec may want them, e.g. a job that
  removes a feature and its tests). No → `F round-new <id> factory`. Yes → `F board <id> push accepted_paths '"<path>"'` for
  each and `F gate <id>` again; they are then listed, not blocking. In Autopilot it never asks: the builder gets a fix round.

`GATE: FAIL` → `F next` starts a builder fix round (the builder gets the file as `gate:`), no reviewer is spawned, and the
round counts toward the fix cap; at the cap it escalates. `GATE: PASS` → `F next` returns `run slow <id>`: it starts the slow
parts in a detached background process and returns at once, then the next `F next` spawns the reviewers. **Why:** on 215
shipped jobs no review finding was a plain check failure, but every late failure came from a slow suite that ran only
after all reviews had passed, and nothing mechanical stopped a skipped or deleted test.
**Slow suites and the browser reviewer:** `F slow` gives its commands `FACTORY_E2E_PORT` (the first free port in
5200-5299, never the dev-server range 5180-5199), so an e2e server never shares the port the uiux reviewer's dev server is
on. An e2e command must start its own server on that port and must not reuse one that is already running
(`reuseExistingServer: false`); a repo whose e2e config has a fixed port keeps that port, which must differ from
`factory/.dev-port`. The slow commands run one after another, never in parallel.
