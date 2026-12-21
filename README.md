# factory-skills

Two Claude Code skills for shipping code changes with agents:

- **`/factory`**: a software factory. A change goes through intake → spec → build → checks → parallel reviews
  (security, code, UI, database) → approve → report, driven by a small Python state machine (`F`) and 8 subagents.
  It edits your checkout on a `feat/`, `fix/` or `chore/` branch from `development` and commits nothing until you run
  `/factory ship`.
- **`/app-build-starter`**: sets up a repo's agent docs from your PRD (AGENTS.md, ARCHITECTURE.md, DESIGN.md, a MoSCoW
  split seeded into the factory backlog). No app code.

## Install

```sh
npx skills add SidClark576/factory-skills
```

Choose Claude Code when asked (a global install puts both in `~/.claude/skills/`). Needs `python3` (3.9+), `git` and
Claude Code.

## Quick start

```text
/factory init            # once per machine and per repo: agents, the F / fclaude / fjob commands, factory/ + project.md
/app-build-starter       # optional: agent docs and a MoSCoW backlog from your PRD
/factory <feature>       # build something
/factory ship <id>       # after you read the report: commit (and push through no-mistakes, if you use it)
```

`/factory init` is safe to re-run: it only adds what is missing and never overwrites a file you changed (`--force`
replaces it and keeps a backup). Flags: `--machine-only`, `--project-only`, `--project-agents` (agents in the repo's
`.claude/agents/`), `--force`, `--json`. Outside Claude: `python3 ~/.claude/skills/factory/scripts/init.py`.

Every job branches from and targets `development`; create it once
(`git switch -c development && git push -u origin development`). Review `factory/project.md` after init: values
marked `(unverified)` are guesses.

## Optional tools

None of these is required. `/factory init` detects each one and sets the fallback for you.

| Tool | What it adds | Without it |
|---|---|---|
| no-mistakes | `/factory ship` pushes through a review, test and PR pipeline | `no-mistakes: declined`: ship commits locally only |
| Orca | `fjob` (a job in its own worktree), Cursor or Codex builders as workers | run `/factory` in a normal `claude` session; `F wt` for a second checkout |
| Trail (`@trailhq/trail-code`) | code navigation for agents | agents use grep |
| slopcheck | an erosion gate on TypeScript diffs | `Slopcheck: no`: the gate is skipped |
| agent-browser | UI checks in a real browser | UI checks become hand checks in the report |
| gh | `/factory run <issue>`, PR state | no issue-driven jobs |
| TLC (Java + `~/.claude/factory-tools/tla2tools.jar`, v1.7.4) and the `statechart` skill | a TLA+ model at spec time for code listed under project.md's optional `Model flows:` key (races between concurrent callers) | no job is modelled |

Companion skills the agents use when installed (`test-driven-development`, `systematic-debugging`,
`verification-before-completion`, `writing-plans`, `security-audit`, `test-pyramid`, `grill-me`, `walkthrough`,
`supabase-postgres-best-practices`, `principle-*`, `ponytail`, `no-comments`) are all optional: without one, the agent
applies the rule its own instructions state.

## Lean launch

`fclaude` starts Claude Code with `skills/factory/launch/settings.json`: no MCP servers, claude.ai connectors or plugin
sync, so a factory session starts with far less context. Use it like `claude`.

## Layout

```text
skills/factory/            SKILL.md, agent-rules.md, references/, agents/ (8 subagents), launch/, scripts/ (fctl.py = F, init.py, tests)
skills/app-build-starter/  SKILL.md, references/
```

Tests: `for t in skills/factory/scripts/test_*.py; do python3 "$t" || break; done`

## Credits

Grown from the software-factory example in
[zazencodes/zazencodes-season-3](https://github.com/zazencodes/zazencodes-season-3) (`src/software-factory-claude-code`).
MIT licensed.
