# Factory extras

Moved out of SKILL.md to keep it short. Read the section SKILL.md points at when it applies.

## Nightly learning

Nightly learning: at 08:00 (Manila, after the user's night shift) scripts/learn.py turns the night's reviews and human rounds into at most 5 proposals in
~/.claude/factory-learn/<date>.md; nothing changes until the user says "apply factory learning <date> <numbers>".
Each proposal is `Type: check` (a lint rule, test, gate check or check command, built by the /factory job on its `Run:` line) or
`Type: prose` (a line for an agent file, lessons.md or project.md, only for judgment a machine cannot check).

## Persistent agents

**Persistent agents** (project.md `Agents: persistent`; default fresh). The builder and reviewers of a job are parked
between rounds and resumed with `SendMessage` instead of cold-started, so a fix round skips re-reading the spec and diff,
and a reviewer checks its own earlier findings. `F next` decides: it resumes only while the agent's context is under
`Agent context cap` (default 120k) and its transcript is in this session; security is always fresh when the delta touches an
escalate path; the spec-writer and approver are always fresh. **Why the cap:** job 001's resumed builder reached 265k
context, and cost grows with context × calls.

## Workflow loop

**Workflow loop (opt-in: project.md `Loop: workflow`).** Hand the mechanical part of the loop to a workflow instead of
driving it here: whenever `F next <id> --auto` returns `spawn` (or `stopped` with `why: FAIL`), start it and end your turn.

- Call the Workflow tool, with
  `scriptPath: ~/.claude/skills/factory/workflows/factory-loop-cc.js` (expand `~`) and `args: {"repo": "<abs repo root>", "job": "<id>", "session": "<your lock token>"}`
  as a JSON object. It runs the factory-* agent types. One run is 15-40 small agents (mostly haiku clerk steps); that scale
  is this skill's request, above the usual workflow size guideline.

Its completion arrives as your next input (never poll it in a loop). It repeats `F next --auto --no-read`
with a cheap clerk (one clerk call per build or review cycle: `--auto` runs the `cmd` steps and the checks itself), spawns the
agents fresh (never resumed), carries on past a gate, slow-suite or slopgate FAIL (the next `--auto` starts the fix round), and returns `{stopped, next, notes}` at the
first step that needs judgment or the user, and at a spawn entry with `worker` (`Builder agent:`, stopped `orca-worker`). Then handle `next` with the table above (and `notes` like `F build-done`'s or
`F review-done`'s output), and run `F next` again: state lives in factory/, so the next `spawn` simply starts a fresh run.
**Why:** the chat orchestrator re-reads this whole conversation on every call and was 30-73% of each job's cost; the
workflow's clerk starts small every step. Without `Loop: workflow`, drive the loop here as before.
Spawn entries may carry a `second` hint (project.md `Second opinion: codex, cursor`): on the job's first full review round, outside the fast lane,
one review from another model family runs beside the Claude reviewers as a read-only CLI in the checkout (10-min cap each), Codex gpt-5.6-terra first,
then Cursor grok-4.6. It writes `rounds/<n>/second.md`; review-done records it as `second_opinion` {provider, model, thread_id, status, serious, minor, round},
never as a reviewer verdict; a SERIOUS line makes `F next` ask for a fix round, and the builder reads second.md with the other reviews.
Here in chat, ignore the hint and spawn `model` as usual; Codex and Cursor tokens are not in the job budget. A `cursor` hint (old `Cursor:` field) is ignored.

## Dashboard

**One dashboard per repo**, started from that repo (a `wt` or Orca worktree serves the main checkout's board). `F dash` prints
`{url, port, running}`: the repo's saved port if it still answers as this repo, else the first free port from 9000 that no
other repo has saved (a stopped dashboard keeps its place, so each repo's pinned Orca tab stays valid). It writes the choice to
`factory/.dashboard-port`. `F serve` (no argument) runs `F dash`, says "already running" if it is, else serves on that port
(127.0.0.1 only, refuses other Host names, so neither the network nor another website can read the job files) and prints the url.
Start it with `run_in_background`. If `F serve` says the port is taken, run `F dash` again. Never stop a process you did not start.

The page is the skill's own `dashboard.html` (no copy in the repo, so an edit shows on the next reload). It serves only this repo's
`factory/`, under `r/<name>/`. Its **⏻ Stop** button (top right) shuts the server down; that ends the background task normally:
don't restart it or report it as a failure; the next `F dash` + `F serve` starts it again. A UI job's report has a **UI walkthrough**
button (the uiux reviewer's recorded walk, screenshots and `## Walkthrough` steps); mention it when you point the user at the report.
Every round's `shots/` folder is also a tab under "all files". The old all-in-one dashboard (port 9000 for every repo) is retired.

## Why the cost rules exist

Cost = tool calls × context size: every call re-reads the whole conversation. Job 001 cost ~36M weighted units (builder 265k
context × 252 calls, twelve full review waves); in the next two jobs the orchestrator was 67-73% of the cost (240-285 calls).
So: small contexts, few calls, one `F` call per step, full reviews only at milestones.

## Orca automations

Orca (the app) can run the factory's background jobs as Automations instead of launchd. Only nightly learning is on: the auto-resume and issue automations start sessions on their own, so they stay `--disabled` (auto-resume is reminder-only in launchd). Each was created `--disabled`; the
precheck (a shell command, exit 0 = run, anything else = skipped) holds all the rules, so the agent only starts when work is due.
`orca` = `/Applications/Orca.app/Contents/Resources/bin/orca`. Test one with `orca automations run <id>` (it skips the precheck).

| Automation | Trigger | Precheck | Prompt |
| --- | --- | --- | --- |
| factory auto-resume: <repo> | `*/15 * * * *` | `autoresume.py --emit <repo>` | read `~/.claude/factory-autoresume/<repo>.next`, run it with the Skill tool |
| factory issues: <repo> | `*/15 * * * *` | `autoresume.py --issues <repo>` | read `<repo>.issue.next`, run it with the Skill tool |
| factory nightly learning | daily 08:00 `--timezone Asia/Manila` | none | run `learn.py`, reply with its output (`--extra-agent-args="--model haiku"`) |

All three use `--provider claude --workspace path:<repo> --workspace-mode existing`. Never run the launchd job and the Orca
automation for the same repo and purpose.

**Issue trigger.** Opt in per repo with `Issue trigger: yes` in project.md. The precheck starts at most one job at a time (no open
job, no claude session in the checkout), 3 starts per 24h and 2 tries per issue, lowest issue number first. The prompt only ever holds
`/factory run <n>`: the issue text reaches the job through `F issues <n>`, which checks the author, the `factory` label and edits.
No Orca Cloud is involved (polling with your own `gh` sign-in); Orca's GitHub bot events (`github.labeled`) need Cloud and a bot.

**Permissions.** Orca starts Claude with `--dangerously-skip-permissions` by default. Before enabling an automation that works
unattended, set Settings → Agents → Agent Permissions to Auto (or Manual).
