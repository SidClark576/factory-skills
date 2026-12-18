---
name: app-build-starter
description: "Start or port a project's agent docs from the owner's PRD, any stack: a lean AGENTS.md (CLAUDE.md only imports it), ARCHITECTURE, ARCHITECTURE-ESSENTIALS, DESIGN for UI, a MoSCoW split seeded into factory/backlog.md, optional OpenWolf and Trail. Prototype path: a one-line idea to slim docs /factory can build. No app code. Separate from /factory."
---

# App Build Starter

`~/.claude/skills/factory/` below means the installed `factory` skill's folder (a sibling of this skill's
folder). Without the factory skill, write the docs and `docs/moscow.md` anyway and skip the backlog seeding. Companion
skills named here are optional: if installed, use them; otherwise apply the core rule directly.

Writes a project's docs, rules and memory setup. Never app code, never another
project's memory, bug log, learnings or domain content: only the shape ports.

Write only what the PRD, the code or the owner's answers say. Every
stack-specific line comes from the target's own stack. A section with nothing
real to say is left out, with one line in its place: `<Section>: left out,
<reason>.` Never filler, never an invented rule, trap or look.

Templates live in `references/`, one file each. Read one only when its step
runs.

## 1. Pick the path

- **Full** (default): the owner has a PRD.
- **Prototype / MVP**: the owner says it is a prototype or MVP, or gives only a
  one-line idea and no PRD.
- **Upgrade**: the target's AGENTS.md says `Doc set: slim (prototype)`. Run
  Full with these changes: the PRD is the owner's new PRD if they give one,
  else `docs/PRD.md`; step 3 tags only requirements not already in
  `docs/moscow.md` and adds them to it (existing lines stay, a moved item is
  moved only on the owner's say); step 4 appends; step 7 rewrites AGENTS.md
  from the full template, drops the `Doc set` line and carries over every
  project rule and convention already in it.

## 2. Read, then interview

Read the PRD as given, wherever it lives (a repo file, another folder, a URL
or connected doc). Record its path or link; never copy or rewrite it. A path
inside the repo is written relative to the file that links it; one outside is
written absolute. If the target has code, read its manifests and config
(package.json, pyproject.toml, go.mod, Cargo.toml, app.json, lint config,
migrations, CI files) before asking.

Ask only what the PRD and the code leave open. One AskUserQuestion batch per
round, at most 4 questions, recommended answer first. Write down every
question asked; the report lists them.

| Ask about | Only if not already known | Drives |
|---|---|---|
| Target path | always unless given | where everything goes |
| Stack: language, framework, database, ORM, package manager | from manifests or PRD | ARCHITECTURE §2, AGENTS commands and conventions |
| API style: typed RPC, REST, GraphQL, server actions, none | when the framework allows more than one | ARCHITECTURE §3, ARCHITECTURE-ESSENTIALS §1 |
| Auth, and any second enforcement layer (row-level rules, gateway) | from PRD | ARCHITECTURE §5, ARCHITECTURE-ESSENTIALS §4 |
| UI or not; if UI, devices and the widths every change must work at | from PRD | AGENTS Devices line, DESIGN.md |
| Test command; ships through no-mistakes or `/factory ship`? | from manifests | AGENTS commands, `.no-mistakes.yaml` |
| Base branch every PR targets | always; recommend `development` (the factory refuses any other) | AGENTS Git workflow |
| OpenWolf? Trail? Which agents besides Claude Code | always ask; never assume | steps 5-6 |

Prototype / MVP path asks only the MoSCoW questions (step 3) plus stack and
target path. It takes `development` as the base branch, sets up no OpenWolf
or Trail, and leaves widths for the full run.

## 3. MoSCoW split

Tag every PRD requirement (prototype path: every item the owner lists) with
one tier. Definitions, word for word from the factory
(`~/.claude/skills/factory/references/stages/intake.md`):

- **Must**: the release fails without it. Must is the smallest release that still works.
- **Should**: important, but not launch-blocking.
- **Could**: nice if scope allows.
- **Won't**: explicitly out of scope for now; written down so nobody re-proposes it.

Challenge each Must with "does the release fail without it?"; anything that
fails the test moves down. Show the owner the split and get a yes.

Write it to `docs/moscow.md` from `references/moscow.md`. Why there: the
owner's PRD stays untouched, `factory/` is gitignored so the backlog alone
would live on one machine, and one committed file is what a later run, a
teammate and the factory (list it under `Read first` in
`factory/project.md` when that file exists) all read. Won'ts are recorded
there and never built or put in the backlog.

## 4. Seed factory/backlog.md

Format, checked against `_next_phase` in `~/.claude/skills/factory/scripts/fctl.py`
and `/factory next` in its `references/commands/next.md`: one unticked line per
Should and Could, Shoulds first, no `(from <id>)` (that suffix marks a chained
phase of a running job; `_next_phase` skips a line without it, and
`/factory next` takes the first unticked line):

```
# Backlog
- [ ] (S) <item>
- [ ] (C) <item>
```

`factory/backlog.md` exists: keep every line; append only items whose text,
with the `(S)`/`(C)` tag and any `(from <id>)` suffix stripped, is not on a
line already, ticked or not.

`factory/` missing: create only `factory/backlog.md`, and add the factory's
`.gitignore` lines (`# factory (local workflow state, never committed)` then
`/factory/` and `.claude/settings.local.json`, the lean-launch file the factory
seeds in each worktree). The factory's first run still bootstraps; its step 1 keeps an
existing `backlog.md`.

Musts are not backlog lines: they are the first `/factory <Must>` jobs.

## 5. OpenWolf (only if chosen)

Follow `references/openwolf.md`. It runs before the docs because
`openwolf init` writes into CLAUDE.md.

## 6. Trail (only if chosen)

Follow `references/trail.md`. It runs before the docs because `trail init`
writes its block into AGENTS.md.

## 7. Write the docs

Prototype / MVP path: `docs/PRD.md` from `references/prd-mvp.md` (the one
case this skill writes a PRD, because none exists), AGENTS.md and
ARCHITECTURE-ESSENTIALS.md only, then CLAUDE.md.

Full path, each from its template:

1. `ARCHITECTURE.md` from `references/architecture.md`.
2. `ARCHITECTURE-ESSENTIALS.md` from `references/essentials.md`.
3. `DESIGN.md` from `references/design.md`, UI projects only.
4. `AGENTS.md` from `references/agents-md.md`, written around any block a
   tool already put there.
5. `CLAUDE.md`, replacing whatever a tool wrote, is exactly:

   ```markdown
   # CLAUDE.md

   @AGENTS.md
   ```

AGENTS.md rules (all paths):

- One rules file for every agent; agent-specific files only point at it.
- The base branch appears once, in Git workflow.
- Budget: AGENTS.md is at most 200 lines (prototype 100), tool blocks
  included. Every line is something an agent cannot learn from the code:
  no folder trees, no repeated rules, nothing lint or a test already
  enforces (point at the config in one line instead).
- No block twice. A framework's generated agent rules (Next.js and the like)
  stay inside their markers exactly as the tool wrote them. Trail's block is
  the exception: its contents become the short block in `references/trail.md`.
- Ponytail and the no-comments rule are in the template; keep them verbatim.
- Testing is the one-runnable-check rule. Never a multi-layer test pyramid
  or a coverage target.

## 8. No-mistakes test command

Only if the repo ships through no-mistakes or `/factory ship`: write
`.no-mistakes.yaml` with the real test command.

```yaml
commands:
  test: <the project's test command>
```

If the command excludes suites with a flag that replaces the runner's own
ignore list, repeat that list in the flag. `commands.test` must pass in a
fresh worktree: no-mistakes runs it in a new checkout with no installed
dependencies, so it installs them from the lockfile first (e.g.
`npm ci --prefer-offline --no-audit --no-fund && <test>`, or the package
manager's frozen-lockfile install), never `npm install` and never a bare `npx`
with no install step; no local-only dependency or preset, no `pkill` of a dev
server.
Where the repo has CI, suggest lint, typecheck, unit and build as parallel jobs
and skipping heavy end-to-end suites on docs-only changes. Never run
`no-mistakes init`; the owner commits the file to the base branch.

## 9. Check, then report

- `grep -n "{{"` on every Markdown file written prints nothing.
- `wc -l AGENTS.md` is 200 or less (100 on the prototype path) and
  `wc -l ARCHITECTURE-ESSENTIALS.md` is 200 or less.
- No doc contradicts AGENTS.md: DESIGN.md and the architecture docs never
  tell an agent to write a code comment, and a rule in two docs says the same
  thing in both (better: lives in one and is pointed at from the other).
- No framework, database or tool name appears that is not in the target's
  manifests, PRD or answers.
- Every left-out section has its one-line reason.
- The lines this run added to the backlog match
  `^- \[ \] \((S|C)\) .+$`, its Shoulds before its Coulds.
- CLAUDE.md is the three lines above.

Report: files written, interview questions asked, the MoSCoW split, what was
left out and why, and what the owner must do: commit; start the Musts with
`/factory <Must>` (not `/factory next`, which takes a Should); add
`docs/moscow.md` to `Read first` in `factory/project.md` after the factory's
first bootstrap; OpenWolf's
reflection gap; Trail's rewire commits and fresh-clone init. Prototype path
also says: "`/factory` builds the Musts next; a later run of this skill
upgrades the docs without losing the backlog."
