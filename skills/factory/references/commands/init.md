# /factory init

**/factory init [--machine-only | --project-only] [--project-agents] [--force].** One command for a new machine and a new
repo. It is only this: no GUARD, no job, no lock, and doctor runs at its end, not first. Run `F init <flags>` (or, before
`F` exists, `python3 <this skill's folder>/scripts/init.py <flags>`) from the repo root, show the user its output as printed,
then stop. Safe to run again: it only adds what is missing.

What it does (scripts/init.py, stdlib Python):

- **Machine** (skipped with `--project-only`):
  - copies the bundled `agents/factory-*.md` to `~/.claude/agents/` (`--project-agents`: the repo's `.claude/agents/`).
    Each file prints `installed`, `unchanged`, `updated` (still init's own earlier copy) or `skipped (customized)`.
    A file the user edited is never overwritten without `--force`, which keeps a `.bak-<time>` copy.
  - writes `~/.local/bin/F` (runs `scripts/fctl.py`), `fclaude` (`claude --settings launch/settings.json`, the lean
    launch) and `fjob` (`scripts/fjob`). It replaces only its own wrappers; a hand-made wrapper that already runs this skill
    counts as unchanged; any other file is skipped unless `--force` (backup kept). Prints the `export PATH=…` line when
    `~/.local/bin` is not on PATH.
  - probes the tools: required `python3`, `git`, `claude` (missing = exit 1); optional ones with their fallback:

    | Tool | Used for | Without it |
    |---|---|---|
    | gh | /factory run, PR state | no /factory run; ship still commits and pushes |
    | no-mistakes | the ship pipeline | `no-mistakes: declined`: /factory ship commits only |
    | orca | fjob, Orca workers | run /factory in a claude session; `F wt` for a second checkout |
    | trail | agents' code navigation | agents use grep |
    | slopcheck | the erosion gate | `Slopcheck: no` |
    | agent-browser | UI checks in a browser | UI checks become hand checks |
    | bun | bun projects | the project's own package manager |

- **Project** (inside a git repo; skipped with `--machine-only`, refused in a `.claude/worktrees/` checkout and in a linked
  worktree whose main checkout has `factory/`, where `F adopt` is the step):
  - creates `factory/jobs/`, `board.json`, `backlog.md`, `lessons.md`, `escaped.md` only when missing (never rewrites a
    backlog `/app-build-starter` seeded);
  - writes `factory/project.md` from the manifests (package.json and its lockfile, pyproject.toml, go.mod, Cargo.toml,
    supabase/, prisma/, UI folders) only when it is absent (`--force` rewrites it, keeping a backup). `Slopcheck: yes` only
    for TypeScript with slopcheck installed; `no-mistakes: declined` only when the CLI is missing and there is no
    `no-mistakes` remote; `Code navigation:` only when trail is installed. Guesses are marked `(unverified)`;
  - adds `/factory/` and `.claude/settings.local.json` to `.gitignore` under `# factory (local workflow state, never
    committed)` when git does not ignore them yet, and says when factory files are already tracked;
  - runs `F doctor` and prints problems, missing fields and warnings, then the next steps (commit `.gitignore` alone,
    create or push `development`, review project.md, then `/factory <feature>`).

Exit 0 = ready; 1 = a required tool is missing or doctor found a problem (the output names it); 2 = bad flags or
`--project-only` outside a git repo. After init, bootstrap.md step 4 (AGENTS.md documents setup and commands) is still yours.
