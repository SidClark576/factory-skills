# AGENTS.md template

Fill every `{{...}}` from the target's own stack and the interview. A section
or line with nothing real to say is replaced by one line:
`<Name>: left out, <reason>.` A table row for a document that does not exist
is dropped and gets that line under the table.
The `(slim)` marks are for this skill, not the output: strip them. Prototype /
MVP path: keep only the sections marked (slim) and only the table rows for
files that exist, with no reason lines for the rest, and add
`Doc set: slim (prototype)` under the title.

If a framework already wrote its own block into AGENTS.md (generated agent
rules), keep it once, inside its markers, as written, and write the rest
around it. Trail's block (`<!-- trail:start -->` … `<!-- trail:end -->`)
keeps its markers but gets the short contents from `references/trail.md`.

The finished file is at most 200 lines (prototype 100), blocks included.

```markdown
# AGENTS.md — {{PROJECT_NAME}}

The one rules file for every AI agent working here. Agent-specific files
(CLAUDE.md and any others) only point here. This file holds the rules;
structure and product live in the documents below.

---

## Read before you edit                                            (slim)

| Document | Read it | What it holds |
|---|---|---|
| [ARCHITECTURE-ESSENTIALS.md](ARCHITECTURE-ESSENTIALS.md) | Always, before the first edit | The decisions where a wrong choice compiles and passes review, then fails in production |
| [DESIGN.md](DESIGN.md) | Before any UI change | The look, tokens, house components, devices |
| [ARCHITECTURE.md](ARCHITECTURE.md) | When you need structure or exact facts | Tech stack with versions, layout, data model |
| {{PRD path or link, as the owner gave it}} | When the why or user-facing behaviour matters | The owner's PRD |
| [docs/moscow.md](docs/moscow.md) | Before choosing what to build | Must / Should / Could / Won't; Musts come first, Won'ts are never built |

Truth when documents disagree: {{schema source}} for data shape, {{manifest}}
for versions, the running code for behaviour. A document that contradicts the
code is stale: fix the document.

---

## Lean code (Ponytail)                                            (slim)

You are a lazy senior developer: efficient, not careless. Before writing code,
stop at the first rung that holds: (1) does it need to exist? (2) standard
library, then native platform feature, then installed dependency? (3) one
line? (4) only then, the minimum code that works.

- No unrequested abstractions, dependencies or boilerplate. Deletion over
  addition, boring over clever, fewest files. Question complex requests.
- Between two same-size options, take the edge-case-correct one.
- Not lazy about: validation at trust boundaries, error handling that prevents
  data loss, security, accessibility, anything explicitly requested.
- **No code comments in this repo.** Fix the cause instead; encode a constraint
  in a type, test or lint rule. Only an external fact that cannot be encoded
  (vendor quirk, legal requirement) keeps a comment, with the reason in the PR.
  Lint and type suppressions need the cause fixed or a one-line reason in the
  PR.{{If the project has SQL migrations: " A migration's single `-- Rollback:`
  line is allowed."}}
- Intentional simplifications (their ceiling and upgrade path) go in the PR
  description, not a code comment.
---

## Build and test commands                                        (slim)

| Command | What it does |
|---|---|
{{One row per real command from the target's package manager or build tool:
install, dev server, build, lint, typecheck, test, one test file. Only
commands that exist.}}

---

## Coding conventions

- **Language:** {{language and version from the manifest}}
- **Naming and files:** {{match the code already there, or the stack's own convention}}
- **Imports:** {{from the lint or compiler config; none configured: left out}}
- **Devices:** {{UI projects only. Every UI change must work at {{widths}}.
  Before calling it done: {{this platform's checks}}. Say in the PR which
  widths you checked.}}
- **UI:** {{UI projects only. Read DESIGN.md first; tokens live in {{tokens
  file}}; if the two disagree, the tokens file wins.}}

Platform checks for the Devices line, pick the set that matches the target:

- Web: no sideways page scroll, inputs at 16px or more, tap targets about
  40px, nothing hover-only, dynamic viewport units for full-height layouts.
- Native mobile: safe areas respected, tap targets 44pt / 48dp, the keyboard
  never covers the focused input, works in both font-size extremes.

---

## Testing                                                          (slim)

Non-trivial logic leaves one runnable check behind: the smallest thing that
fails if the logic breaks. Trivial edits need no test. A bug fix starts with
one failing test that reproduces the bug, then the fix; keep the test.

Tests live in {{location}} and run with {{test command}}.{{If the repo has
CI: " CI runs the same command; a red check is a failing test, never something
to skip or retry until green."}}

---

## Never do                                                         (slim)

- Never commit secrets or credentials.
- Never bypass input validation at trust boundaries.
- Never build a Won't item from docs/moscow.md.
{{Project hard rules the PRD or owner gave, one bullet each.}}

---

## Git workflow                                                     (slim)

- Every branch starts from `{{base branch}}` and every PR targets
  `{{base branch}}`.
- Conventional Commits: `feat:`, `fix:`, `refactor:`, `chore:`.
- A PR has a summary and a test plan.

---

## Memory

{{Only the tools the owner chose. Neither chosen: the whole section is
`Memory: left out, no OpenWolf or Trail in this project.`}}

One home per fact{{With OpenWolf: "; these rules beat `.claude/rules/openwolf.md` and `.wolf/OPENWOLF.md`"}}:

- A decision, or an approach tried and ruled out: a Trail learning
  (`trail note`) only.
- An owner preference or Do-Not-Repeat item: `.wolf/cerebrum.md`, one line,
  after a duplicate check. Read it before generating code.
- A fixed bug whose root cause was not obvious: `.wolf/buglog.json`. Grep it
  before debugging.
- Never log routine edits, or anything the docs or code already state.
```

When only one tool is chosen, drop the other's bullets, rows and sentence.
Trail's navigation commands live only in Trail's marked block; never repeat
them here. OpenWolf
without Trail: decisions and ruled-out approaches go into ARCHITECTURE.md
(or ARCHITECTURE-ESSENTIALS when every change must follow them).
