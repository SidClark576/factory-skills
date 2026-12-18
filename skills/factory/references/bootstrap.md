# Bootstrap

Read this only when `factory/` is missing in the repo, or when `factory/project.md`
is missing or lacks a field the template below has. It runs once per repo.
`F init --project-only` (scripts/init.py) does steps 1-3 and the no-mistakes part of step 5 in code; then check its
(unverified) values and do step 4.

1. `mkdir -p factory/jobs`. Write `board.json` as `{ "jobs": [] }`, `backlog.md` as
   `# Backlog\n`, `lessons.md` as `# Lessons\n`, `escaped.md` as `# Escaped bugs\n`, each only if it does not exist yet:
   never rewrite one that does (`/app-build-starter` seeds `backlog.md` with Should/Could lines before the first run).
2. Write `factory/project.md` from the repo's docs, package manifest, CI config
   and `git log`. Ask only if the base branch is genuinely unclear.

   ```
   # Project profile
   Language / framework:
   Package manager:
   Install command:
   Dev server:        command + how to set the port (e.g. npm run dev -- --port <port>)
   Check command:     lint: … · test: … · build: …
   Fast check:        optional; `label: command · …`, the parts `F gate` runs before the reviewers. Absent → the lint,
                      typecheck and unit-test parts of Check command (never e2e, pgTAP or anything needing a running stack)
   Protected paths:   optional; comma-separated globs (`*` also matches `/`) a job may add to but not modify or delete.
                      Absent → .no-mistakes.yaml, .github/workflows/**, eslint.config.*, .eslintrc*,
                      tsconfig*.json, supabase/config.toml, vitest.config.*, jest.config.*, playwright.config.*
   Docs links:        optional; `block` makes a broken docs link fail `F gate`. Absent → it is a WARN line only
   Warm-up:           optional; what makes the checks runnable, started in the background while the spec is written
                      (e.g. `npm ci && supabase start`). It must not write tracked files: `npm ci`, not `npm install`,
                      which can rewrite the lockfile. Leave out when the checks need nothing running
   Base branch:       development, always (user policy: jobs branch from origin/development, PRs target it; main is
                      release-only). `F doctor` reports anything else as a problem and the factory refuses to run
   Read first:        AGENTS.md, CLAUDE.md, CONTRIBUTING, design docs…
   Conventions:       5-10 bullets: naming, imports, test location, styling tokens
   Security hotspots: auth, tenancy, secrets, public endpoints, payments
   Escalate paths:    globs that always get a security review and a line under the report's Risks (migrations/**, .env*,
                      billing/**, package-lock.json, .github/**); they escalate only with a failed review or a live step
   Model flows:       optional; globs of code where concurrent callers check a value and then act on it (counters, caps,
                      "only one may win" checks, webhooks that can be redelivered). A job whose Scope touches one gets a
                      TLA+ model at spec time (about 10 minutes) and never the fast lane. Needs java on PATH and
                      ~/.claude/factory-tools/tla2tools.jar (TLC v1.7.4). Absent → no job is modelled
   Database:          engine + where migrations/RLS live; path to supabase-postgres-best-practices or "none"
   Has UI:            yes/no; UI paths (globs) and where tokens/components live
   Device widths:     optional; the widths UI checks must cover when the repo's docs name them (e.g. 360 390 768 1024);
                      absent → 1280 and 320
   Browser support:   optional; what "safe to use" means for web platform features, e.g. `Baseline Widely available` (the
                      default) or `Safari 16.4+, Chrome 120+` when the users' devices are known (old tablets, kiosks)
   Worktree links:    optional; comma-separated paths (relative, ignored by git) that `/factory wt` links into a second checkout besides
                      `.env*` and `node_modules`, e.g. `.local/test-login.json`. Links, never copies: a secret stays in one file
   Tool-owned paths:  optional; comma-separated globs of tracked files a tool rewrites on its own (added to fctl.py's TOOL_PATHS:
                      Trail's hooks, `.cursor/hooks.json`, `next-env.d.ts`). A change there never makes the tree dirty (stages/guard.md)
   Ship review:       optional; `skip` = a trial: `/factory ship` passes `--skip review` to no-mistakes when every factory reviewer
                      passed in the last round (`F ship-review`). Absent = the review runs, as before. Only the user sets it
   Auth for local checks:  local | test-project | hosted | none
                      local = the dev server's auth runs on this machine (e.g. `supabase start`)
                      test-project = a dedicated non-production project the user approved for tests
                      hosted = the dev server signs in against a real hosted project (a live system)
                      none = the app has no login
                      Check the dev server's env/config to find out; don't assume.
   Test login:        path to a gitignored file with an account for a `local` or `test-project` backend,
                      else "none". Never the credentials themselves.
   Job budget:        weighted token units per job (default 15M); the factory warns at 80% and asks at 100%
   Slopcheck:         yes (TypeScript) / no
   Slopcheck command: optional; default `slopcheck` on PATH (used as audit|baseline|delta … --no-clones)
   Code navigation:   optional; the tool agents use before opening files, e.g. `trail: trail ask "<task>" --source · trail grep · trail skeleton · trail callers`.
                      Detect with `command -v trail graft`; none found → leave it out (agents use grep)
   Issue trigger:     optional; `yes` lets an Orca Automation start `/factory run <n>` for an open issue labelled `factory` (see references/extras.md "Orca automations")
   Models:            optional overrides, e.g. `builder=opus security=opus` (default: `F next` picks by size and risk)
   Builder agent:     optional; `claude` (default), `cursor` or `codex`. Not claude = the builder runs as an Orca worker in this
                      checkout (SKILL.md spawn); reviewers, approver and spec-writer stay on Claude
   Builder model:     optional; provider model id for that worker, e.g. `grok-4.6` (absent = the agent's own default)
   Fallback agents:   optional; only for references/fallback.md (no Claude): `role=agent[:model]` per role, e.g.
                      `builder=cursor, code=codex:gpt-5.6-terra`. Unlisted roles keep the default
                      builder=cursor code=codex security=codex uiux=cursor database=codex approver=codex spec-writer=cursor
   Benchmark:         optional, a local command that prints timings (test-pyramid's perf layer; absent = perf is N/A)
   Second opinion:    optional, workflow loop only, e.g. `codex, cursor` (one review from another model family per job, in order of fallback)
   Report style:      terse | plain (default plain)
   Autopilot:         yes / no (default no). yes = no mid-run stops a fix round can solve: up to 5 fix rounds, and
                      Claude decides open questions, options and money/unsure escalations, listing each for the final review
   Agents:            optional; `persistent` resumes this job's builder and reviewers between rounds instead of cold-starting them
                      (default `fresh`). The approver and spec-writer are always fresh.
   Agent context cap: optional; tokens above which a persistent agent is retired and a fresh one spawned (default 120000)
   Commit trailer:    optional line appended to every ship commit (e.g. a Co-Authored-By); none if absent
   Loop:              optional; `workflow` hands build→review→approve to Claude Code's Workflow tool
                      (references/extras.md "Workflow loop"); absent or `chat` drives it in the chat
   ## Stack checklist   reviewer checks lint/typecheck don't enforce, e.g.
     TypeScript: no `any`/unchecked casts at trust boundaries; parse external data
     React: effects only for syncing with outside systems; derived state not stored; stable keys
     Supabase/Postgres: RLS on every tenant table; tenant id from the session, never the request
   ```

   **Why `Auth for local checks` matters:** agents may not touch live systems. If the
   dev server logs in against a hosted project, no agent can sign in, so every
   signed-in acceptance criterion must be a hand check (or a component test). Job 001
   burned 12 rounds because this wasn't known up front.

3. Keep the factory out of the repository. Add one root-anchored line to the repo's `.gitignore`
   (create it if needed), under a comment: `# factory (local workflow state, never committed)` then
   `/factory/`, plus `.claude/settings.local.json` (the lean-launch file `F wt`, `F adopt` and `scripts/fjob` seed in each
   worktree; a global gitignore usually covers it, this line makes the repo safe without one). Root-anchored so a `factory`
   folder elsewhere in the repo is untouched. Replace any older
   factory lines (`factory/jobs/`, `factory/**`, a bare `factory`). Then check `git ls-files factory`:
   - **Not empty** (an earlier commit already tracked factory files; an ignore rule does not untrack
     them): tell the user to run `git rm -r --cached factory` and include it with the `.gitignore`
     change. If that commit was never pushed they can amend it (`git commit --amend --no-edit`), otherwise
     a separate `chore: stop tracking factory/`. Don't run these yourself.
   - **Why:** job 001's own feature commit swept in six factory files (680 lines) because only some of
     `factory/` was ignored, and they would have shown up in the PR.
   **Then stop.** This is a change to a tracked file, so don't start a job in the same command (it would
   land in the job's diff and block the guard). Ask the user to commit the `.gitignore` change on its
   own (`chore: ignore factory/`), then run `/factory` again. In a repo bootstrapped earlier, do this
   step on the next command if `/factory/` isn't in `.gitignore` yet.
4. Check that AGENTS.md (or CLAUDE.md) documents fresh-checkout setup, the dev
   server command and port, and the exact test, build and lint commands. Fill
   gaps you can verify, mark the rest `(unverified)`, ask the user, show the diff.
5. **Ask** whether to run `no-mistakes init` in this repo. It adds a git remote.
   If no, note `no-mistakes: declined` in project.md and don't ask again. If yes (or `.no-mistakes.yaml` exists), check that
   `commands.test` runs in a fresh worktree: it installs from the lockfile first (no-mistakes' checkout has no
   node_modules; `F doctor` warns on a bare `npx`/`jest`/`vitest`/`npm test`/`npm run`), no local-only deps or presets, no
   `pkill` of dev servers; say in one line when it doesn't. Where the repo has CI, note whether lint/typecheck/unit/build
   run as parallel jobs and heavy e2e skips on docs-only PRs; suggest it once, never edit CI here.

`project.md` is the one place to fix a wrong assumption. Edit it, not the agents.
In a repo bootstrapped by an older version, add the missing fields (and the `.gitignore` rule, step 3)
on the next command, and tell the user in one line.
