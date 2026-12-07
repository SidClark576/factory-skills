# Trail setup (only when the owner chose it)

Trail (`.trail/`) is the code map (`trail ask/grep/skeleton/callers/map`) and
team learnings (`trail note`, `trail check`). Never copy another repo's
`.trail/learnings/` or `.trail/cache/`.

## 1. Init

```bash
which trail || npm install -g @trailhq/trail-code   # ask before a global install; declined or offline: skip Trail, say so in the report
cd <target>
trail init --agents <chosen agents> --no-global --dry-run   # see every file it touches
trail init --agents <chosen agents> --no-global             # add --no-build on an empty repo
trail status
```

`<chosen agents>` uses Trail's ids (`trail init --list-agents`): always
`claude` and `agents` (the id that writes the AGENTS.md block, also read by
Codex), plus `cursor`, `gemini` or others the owner named.

Always pass `--agents` (or `--no-agents`): without it, init wants a picker and
in a non-interactive shell writes nothing and exits 0. Always pass
`--no-global`: `--agents` otherwise removes Trail's user-level wiring for every
agent not listed, which breaks the owner's other repos. On an empty repo run
`trail build` once code exists.

Init writes a fenced block into AGENTS.md (`<!-- trail:start -->` …
`<!-- trail:end -->`). Leave it as written; write AGENTS.md around it.

## 2. .gitignore

```gitignore
.trail/*
!.trail/learnings/
.cursor/hooks.json
```

Learnings are committed so every teammate's agent starts from them; the cache
and hooks stay local. `.cursor/hooks.json` holds per-machine absolute paths.
The shared `.claude/settings.json` calls Trail's hook file, which is now
local, so a fresh clone runs `trail init --agents <chosen> --no-global` once
before its Trail session hook works; say so in the report.

## 3. Advisory CI check (only when the repo has CI)

Add a job to the existing workflow. It warns on a conflict with a recorded
learning and never fails the build. Pin the version that `trail --version`
prints; use the repo's base branch.

```yaml
  trail-check:
    name: Trail Check
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: 22

      - name: Check against Trail learnings
        env:
          BASE_REF: ${{ github.base_ref }}
          DO_NOT_TRACK: 1
        run: |
          npx -y @trailhq/trail-code@<pinned version> check --base "origin/$BASE_REF" \
            || echo "::warning title=Trail check::This PR conflicts with a recorded Trail learning (or the check could not run). See the step log."
```

Not GitHub Actions: write the same step in that CI's syntax (full history,
`--base origin/<base>`, `DO_NOT_TRACK=1`, a warning and exit 0 on conflict).
No CI: skip, and say so in the report.

## 4. Tell the owner

A Trail upgrade rewrites hook files for every wired agent on the next session;
commit that on its own (`chore: trail <version> rewire`), not inside a feature.
