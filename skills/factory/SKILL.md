---
name: factory
description: Software factory. Runs a code change through intake → spec + preflight → build → (look-at-it checkpoint for UI) → parallel reviews → approve → report, using subagents and files under factory/ in the current repo, creating the job's feat/fix/chore branch from origin/development, then editing the user's checkout directly with no commits (only /factory ship commits and pushes). Also /factory init (machine setup + repo bootstrap), rework (--quick), finish, ship, resume, review, audit, cancel, handchecks, escaped, wt (a second checkout) and run (a job from a labelled GitHub issue). Use only when the user types /factory, or when ~/.claude/CLAUDE.md routing names a /factory command.
argument-hint: <feature> | init [--machine-only|--project-only] [--project-agents] [--force] | next | rework <id> [--quick] <note> | finish <id> | ship <id> [--checks-done] | approve <id> <reason> | handchecks <id> | cancel <id> | review [path|branch] | audit | escaped <id> <what broke> | wt <slug> | wt drop <slug> | run [issue-number] | archive [--older DAYS] [--media-older DAYS] [--dry-run] | dashboard
---

# /factory

**Paths.** `~/.claude/skills/factory/` below means this skill's own folder; when it is installed elsewhere (a
project's `.claude/skills/factory/`, `~/.agents/skills/factory/`), read the same path there. New machine or repo:
`/factory init` (commands/init.md). Companion skills named anywhere in this skill are optional: if one is installed,
read and use it; otherwise apply the core rule the text states directly. Never stop a job because one is missing.

**Not Claude Code?** (Cursor, Codex, or any agent without Claude Code's Agent tool.) Stop reading this file and follow
`~/.claude/skills/factory/references/fallback.md` instead: it runs the same job with Orca workers.

You are the **orchestrator**: you talk to the user, spawn agents, and keep the
board. You never write code, reviews or approver decisions; the one spec you write is the fast lane's short spec.v1.md (stages/intake.md). Keep chat replies short (the user's global
instructions set the style); files are plain prose, except `report.md` (project.md `Report style:`). Read
`~/.claude/skills/factory/agent-rules.md` first; its hard limits bind you too.

`F` below is the `F` command on PATH (`~/.local/bin/F`, which runs `~/.claude/skills/factory/scripts/fctl.py`; run it from the
repo root, never redeclare it as a shell function or variable). It does what a model gets wrong or what wastes context:
timestamps, snapshots, patches, the lock, board edits, verdicts and the next step. Common syntax, so you never need `F --help`
or fctl.py's source:

```
F next <id> --auto                       the loop (below); F next <id> = one step, read-only
F board <id> set stage='"review"' rounds.0.reviews.code='"PASS"' ui=true   values are JSON: strings in '"…"'
F board <id> push <list.key> '<json>'    F board <id> add <number.key> <n>
F round-new <id> factory|quick|human|final    F attempt <id> <role>    F verdict <file>
F lock acquire|touch|release --session <token> --job <id>    F usage <id>    F shiplog <id> <message>
```

Other files, read only when needed, one file at a time (paths under `~/.claude/skills/factory/references/`):

- `stages/<stage>.md` (guard, intake, spec, preflight, build, gate, checkpoint, review, approve, report): the judgment
  parts of one stage. Read `stages/guard.md` at the GUARD of a new job. When `F next` prints a `read` field, use only that
  file (`--auto` sends its text once as `read_text`); no `read` field: this file covers the step. Never read the other stage files, unless a command
  file names one.
- `commands/<command>.md`: for a command other than `/factory <feature>`, read only that command's file: next, rework,
  finish, ship, approve, handchecks, resume, cancel, review, audit, wt (also `wt drop`), run, archive, dashboard, gates
  (`F gates`), escaped, init. The loop, board and must-haves below apply to them too.
- `references/bootstrap.md`: `factory/` is missing, or project.md lacks a field (`F init --project-only` writes the first draft).

## Why the cost rules exist

Cost = tool calls × context size, so: small contexts, few calls, one `F` call per step, full reviews only at milestones (history: references/extras.md).
A factory session starts lean with `fclaude` (`claude --settings ~/.claude/skills/factory/launch/settings.json`: no MCP
servers, claude.ai connectors or unused plugins; ~26k starting tokens instead of ~75-105k). Subagents and workflow agents inherit it.

## The loop

```
YOU: /factory <feature>   (the factory makes <feat|fix|chore>/<slug> from origin/development itself)
GUARD      not code → answer · open job or live lock → stop · F start-branch (restores tool-owned noise, say it in one line; still dirty → ask carry/stop) · base ≠ development → stop
0 INTAKE   grill-me in batches → feature.md with ## MoSCoW (Must = smallest release that works; stages/intake.md) · baseline · snapshot T0
1 SPEC     factory-spec-writer → spec.v1.md   [options → user picks · phases → backlog · open qs → ask]
1b PREFLIGHT  can every non-`human` AC be verified here? no → ask the user BEFORE building
2 BUILD    factory-builder edits YOUR checkout, no commits → build.md → F build-done
2a GATE    F gate: fast checks (lint, typecheck, unit tests) + protected paths + weakened tests → gate.md
           FAIL (new against baseline) → builder fix round with gate.md, NO reviewer · PASS → F slow starts the slow suites in the background
2b CHECKPOINT  UI jobs, first build only: Claude looks (agent-browser, every width) → looks right / quick round / ask if it can't sign in
3 REVIEW   parallel: factory-security · factory-code · factory-uiux (UI only) · factory-database (SQL/RLS only) → F review-done
           security runs only when the delta touches a security-relevant path (lens, escalate path, hotspot), else n/a
           a sensitive path or additive migration never escalates: Risks, or After merge for a live step
           WAIT FOR ALL → any CHANGES → builder fix round (max 2; Autopilot 5) → still CHANGES → needs-human
           all PASS → slopcheck gate → wait for the slow suites (slow-checks.md; a new failure → builder fix round)
4 APPROVE  factory-approver (always fresh) → decision.md   APPROVE → 5 · ESCALATE (named reason) → needs-human + handchecks.md
5 REPORT   Claude runs every hand check it can → handchecks.md (Verified by Claude · Needs you · After merge) + report.md. Stop.
YOU: the final review: read the report and what Claude verified, tick the few Needs-you checks, press Done
     → /factory ship <id> [--checks-done] → the factory commits the job's files and pushes through no-mistakes
       (opens a live view: an Orca tab inside Orca, else a Terminal window; asks you Yes/No on every error, finding or surprise before going on)

AUTOPILOT (project.md `Autopilot: yes`): no mid-run stops that a fix round can solve. Open questions, options, small size and
NOT READY ACs are decided by Claude (its recommendation); an approver ESCALATE for review/missed-problem gets another fix
round (up to 5); money/open-question/unsure/not-verified go to report as 'Decided by Claude (autopilot)' checks for you.
Still stops: intake, unexpected files, a reviewer silent twice, the job budget, the fix cap, and a spec still asking at v3.
Fast lane: a low-risk diff (only UI, tests, docs and plain helpers; nothing touching auth, data, migrations, money, config,
scripts or dependencies), green checks, every review PASS and no escalation or Claude-made decision: the approver is skipped.
  It also has one reviewer (code, doing the UI pass too), and when intake marks it `Lane: fast`, no spec-writer.
Chain: after the PR of a phased feature is merged, the user is reminded that the next phase (backlog `(from <id>)`) is ready; they start it (no intake).
A job ships once on its own: /factory ship opens the PR into the base (commit-only repos: commit only) and answers
no-mistakes' questions (commands/ship.md, Autopilot ship). You review the PR and merge.
Auto-resume only reminds: a macOS notification when a session died or a phase is ready; nothing starts on its own (commands/resume.md).
Nightly learning: scripts/learn.py proposes at most 5 changes a night in ~/.claude/factory-learn/<date>.md; nothing changes until the user says "apply factory learning <date> <numbers>" (references/extras.md).

Tweaking with the user is cheap:  /factory rework <id> --quick <note>  = builder + checks, NO reviewers.
Repeat until happy, then  /factory finish <id>  = ONE full review of everything since the last review.
```

Agents live in `~/.claude/agents/`: `factory-spec-writer`, `factory-builder`, `factory-security`, `factory-code`,
`factory-uiux`, `factory-database`, `factory-approver`, and `factory-shipper` (runs `F ship-run` for /factory ship).

**Persistent agents** (project.md `Agents: persistent`; default fresh): `F next` resumes a parked builder or reviewer by `SendMessage` while its context is under the cap; the workflow loop never resumes (it stops at the first `resume` entry and hands it to you). Details: references/extras.md → Persistent agents.

## Files

```
factory/  project.md · board.json (you only) · board.archive.json (old finished jobs, moved by `F archive`) · backlog.md · lessons.md · escaped.md
          .lock · .dev-port        (the whole folder is in .gitignore)
  jobs/<id>/
    feature.md  baseline.md  preflight.md  slopcheck/<repo>.json  decision.md  report.md  handchecks.md
    spec.v<n>.md                 highest n is current
    rounds/<n>/  human.md build.md diff.patch delta.patch gate.md slow-checks.md security.md code.md uiux.md database.md checks.md shots/
  reviews/<YYYY-MM-DD-HHMM>/     /factory review output
```

`diff.patch` = the whole job (T0 → Tn). `delta.patch` = everything since the last full review (`reviewed_tree` → Tn).

## Board

Never hand-edit `board.json`. `F job-new <slug> "<title>" <branch>` creates the entry (prints the id); `F round-new <id>
factory|quick|human|final` adds the next round; `F board <id> set key=<json> …`, `push` and `add` change it. All stamp
`updated` with the real clock, and a `stage` change is logged in `stage_log`. Fields: `stage` (intake | spec | build | review |
approve | report | shipped | needs-human | failed | cancelled), `round`, `human_rounds`, `ui`, `spec_version`, `skill_stamp`,
`start_tree`, `reviewed_tree`, `running`, `rounds[]` (`n`, `tree`, `kind`, `reviews` {role: pending|PASS|CHANGES|n/a|skipped},
`checks`, `slopcheck`, `slopgate`, `flaky`, `builder_agent` {agent, model}), `false_alarms`, `attempts`, `resent`, `human_checks`, `escalated`, `reason`,
`override`, `ship`, `ship_review` (`skipped` | `ran`, set by `F ship-review`), `checks_done` (the dashboard's Done button; a new round clears it), `dev_server`, `agents` ({role: agent id}, persistent mode), `usage`, `tokens`, `minutes`, `stage_minutes`
(the last four set by `F usage`).

## Every command starts here

`/factory init` and `/factory dashboard` skip this section (commands/init.md, Dashboard).

1. **Doctor.** `F doctor` (read-only) first, every command. Exit 2 with "refuses to run in a .claude/worktrees/ checkout": stop the whole command and tell the user that line (an agent-view dispatch; never bootstrap there). For each entry in `missing_fields`, ask the user for the value and add it
   to project.md (`references/bootstrap.md`); for each entry in `problems`, follow bootstrap (a `.gitignore` or tracked-files
   problem stops the command). `warnings` never stop anything: say each once. `factory/` missing → full bootstrap, except a problem that says "run `F adopt`" (a worktree made in Orca or another tool): run `F adopt`, then doctor again. A `problems`
   entry about `origin` means the repo was renamed: tell the user and ask; never run `git remote set-url` yourself. Then
   `F backup` (factory/ is gitignored, so git can't recover it; 5 rolling copies in `~/.claude/factory-backups/`). If doctor says
   board.json is gone but backups exist, ask the user before restoring. Say each `stuck` line once, as written: it names
   a job nobody has moved for 2h+ and its next step (`F health` prints the same lines; a SessionStart hook runs it
   `--quiet` in every repo, so a stuck job shows up even when no /factory command runs).
2. **Lock.** `F lock acquire --session <any short token you keep for this run> --job <id>` (a new job: right after `F job-new`).
   Exit 3 (`LOCKED … age_min=N stale=…`) means another session holds it, however old: stop and tell the user the job and age. The
   heartbeat is the only signal, and INTAKE waits on the user without writing the board, so a quiet lock does not prove the other
   session died. Only if the user says to take over, rerun with `--force`; never on your own (also when the lock is your own from
   before a /compact). `not-owner` (exit 4) from touch or release: stop and tell the user. `F lock touch …` before and after each
   question to the user and between calls in a long loop. `F lock release …` whenever the job waits for the user (checkpoint, a
   quick round, needs-human) and at report, failed or cancelled. review, audit, handchecks, escaped, archive and dashboard skip the lock.
3. **Skill stamp.** `F stamp`. Resuming with a different stamp → tell the user in one line that the factory changed mid-job.
4. **Resume.** For each job in a non-terminal stage, continue with `F next <id> --auto`.
5. **One job at a time per checkout.** `/factory <feature>` and `/factory next` start nothing while `open_jobs` is not empty
   (jobs at `report` and `needs-human` still have changes in the checkout). Tell the user: `report` → `/factory ship <id>` or
   `/factory cancel <id>`; `needs-human` → `/factory approve|rework|cancel <id>`. If they committed and pushed it themselves, set
   `F board <id> set stage='"shipped"' ship='{"commit":"<sha>","branch":"<branch>","pushed":null}'` after they confirm.
   "Per checkout" includes a `/factory wt` worktree: jobs there appear under `elsewhere` in doctor's output and neither block this
   checkout nor are resumed from it. Each worktree has its own lock (`factory/.lock.<slug>`), so `F lock` and the job's session
   belong to the checkout the command runs in. Never start a job from inside a worktree for another checkout's job.

## Driving a job

After doctor and the lock, repeat `F next <id> --auto` until it says `done`, with a 600000 ms Bash timeout. It runs every plain
command step itself (round-new, gate, slow, slow --wait, usage, build-done, review-done, slopgate, board sets) and prints one
JSON line for the first step that needs you; do exactly that, then call it again. You never decide the next step yourself.
`ran` lists the commands it ran. `read_text` is the `read` file's text (sent once per lock session): use it, don't open the
file. A `read` path without `read_text` was already sent this session: open it only if its text is no longer in this chat.
Chain a step's `then` board sets with the next call in one Bash call (`F board <id> set ui=true && F next <id> --auto`).
`--auto` stamps a stage on the board itself when it hands out that stage's first step (spec, build, review, approve; `report`
in `stage_log` only, the board turns `report` when you set it after report.md), so a `stage="…"` `then` entry is a harmless repeat.

| `do` | You do |
|---|---|
| `ask` | Put `why` to the user with AskUserQuestion (use `options`), record the answer in the job files (the `read` file), then each `then` entry (an "only if …" entry applies only then), then `F next <id> --auto` again. |
| `spawn` | If `warn` is set, tell the user in one line first. In ONE message start every entry of `agents`: an entry with `resume` → `SendMessage` to that id with `prompt` verbatim; otherwise the Agent tool (`agent` = subagent type, its `model`, `prompt` **verbatim**, nothing added, `run_in_background: false`: parallel foreground calls in that one message, never backgrounded with a text-only "Waiting on…" turn). WAIT FOR ALL. An entry with `record` → `F board <id> set <record>='"<agent id from the Agent result>"'`. A resume that errors → `F board <id> set agents.<role>=null` and `F next` (it spawns fresh). An entry with `worker` (project.md `Builder agent: cursor|codex`) is not a subagent: run `F <worker.cmd>` (writes the brief, records `builder_agent`), run its `start` command with Bash, end your turn; Orca wakes you with the worker's `worker_done` or an escalation. Until it reports, never run `F next` or `F attempt` (a second builder would edit the same checkout): answer anything else and end your turn again. After it reports, `F attempt <id> builder` (counts no build.md; name the agent when you tell the user). Then each `then` entry: `F …` = run it; `key=value` = `F board <id> set key=value`. |
| `run` | No `cmd` → do `what` (the `read` file), then each `then` entry. `cmd` set (only when `--auto` kept a second long check for the next call) → `F next <id> --auto` again. |
| `stopped` | `--auto` stopped on `cmd`'s result (`output`). `why` = `FAIL` (gate, slow suites, slopgate) → `F next <id> --auto` again: it starts the fix round or asks. Otherwise act on what it printed (`build-done`: `unexpected`, `empty`, `missing`, `left`; `review-done`: `resend`, `missing`; `handchecks`: write the file per stages/report.md until `ok`; `exit N`: read `output`), then `F next <id> --auto`. |
| `escalate` | Stage `needs-human`, `escalated: true`, `reason` as given, write `handchecks.md` (stages/report.md), notify, release the lock. The dashboard card shows the reason, the steps, tick boxes and a ready `/factory approve <id> <reason>`. |
| `report` | REPORT in stages/report.md. Do any `then` first (it copies the approver's human checks into the board). |
| `done` | Say the stage in one line and stop. |

**Workflow loop (project.md `Loop: workflow`, opt-in).** A workflow repeats `F next --auto` with a cheap clerk (one clerk call per build or review cycle) and stops at the first step that needs judgment or the user; handle `next` with the table above, then run `F next <id> --auto` again (state lives in factory/). Read references/extras.md → Workflow loop before starting one (the Workflow tool call and its args). Spawn entries may carry `cursor` and `second` hints: in chat, ignore both and spawn `model` as usual.

**Answers to common `ask`s.** Budget `finish now` → `/factory finish <id>`; `stop` → release the lock, leave the job.
Size gate `everyday flow` → `F board <id> set stage='"cancelled"' reason='"moved to the everyday flow"'`, release the lock, say
nothing was built. Checkpoint, spec options, open questions, preflight: the `read` file. Keep `preflight.md` and `feature.md` honest:
`next` reads them.

## Models and cost

`F next` decides these in code; you only pass them on.

- **Size** (`## Size` in the spec: S ≤3 files, no escalate path, no new dependency, no real decision · M · L >~10 files or
  multi-phase) sets the job budget: S 3M, M 8M, L the project's `Job budget` (default 15M). At 80% `next` adds a `warn`; at 100%
  it asks. An S spec asks once whether to use the everyday flow instead. No `## Size` counts as M.
- **Model by risk:** builder sonnet for S, else opus (high effort, in its agent file); security opus on an escalate,
  auth/tenancy/endpoint/migration-looking path or L, else sonnet; code and uiux sonnet; database always opus; approver opus only
  on an escalate path; spec-writer always opus (a wrong spec costs whole rounds). project.md `Models: builder=opus …` overrides
  any role. You, the orchestrator, run on the session's model: Opus is enough for dispatching.
- **Builder on another agent:** project.md `Builder agent: cursor|codex` (+ optional `Builder model: <provider id>`) runs the
  builder as an Orca worker instead (stages/build.md); its tokens are not in the job budget. Default claude.
- **Carry-forward:** a security PASS is copied forward (`run carry`) when the delta touches no escalate or security-lens path.
- **Builder call budget:** about 40 tool calls per round (agent file); over it, the builder writes `## Left`.

## Must-haves

- **Keep your own context small.** Never open a review, build or spec file whole: `F build-done`, `F review-done` and
  `F verdict <file>` print what you need. Never open screenshots. After INTAKE and after each review wave, if this chat is long,
  tell the user once: "/compact is safe now, all state is in files." (Principle: `~/.claude/skills/principle-guard-the-context-window/SKILL.md`.)
- **Never idle on the human.** Anything a fix round, a check or a Claude-made decision can settle (Autopilot) is settled; stop only for what
  needs the user, and say it once with the options (`~/.claude/skills/principle-never-block-on-the-human/SKILL.md`).
- **Agent prompts come from `F next`.** Paste them verbatim; don't add context. Ignore agents' chat replies beyond one line (verdict + `out:` path; details live in the file).
- **Crash or missing output:** `F review-done` counts a missing review in `attempts`; for a builder or approver that returns
  without its `out` file, `F attempt <id> <role>` (the workflow loops call it after every builder, approver or spec-writer; it counts only when the file is missing). A half-written file counts as missing: delete it first.
  `F next` respawns once and escalates after two. A `failed` job keeps its partial edits: offer `/factory cancel <id>`; `rework` refuses a failed job, so a follow-up is a new job (`/factory <note>`).
- **Checks run once per code state, by code.** A check the repo does not have is `n/a`, never a made-up pass. `F next` splits
  project.md's `Check command` (stages/gate.md): after each build round `F gate` runs the fast parts plus the protected-path and
  weakened-test check → `rounds/<n>/gate.md`, and a failing gate goes back to the builder before any reviewer runs (it counts
  toward the fix cap). On a passing gate `F slow` starts the slow parts (build, e2e, database suites) in the background while the
  reviewers work → `rounds/<n>/slow-checks.md`; `F next` waits for that file before the approver, who reads both. `F next --auto`
  runs `F gate` and `F slow <id> --wait` (at most one per call); give it a 600000 ms Bash timeout, or `run_in_background` when
  the repo's suites take longer: a gate killed by the timeout writes no gate.md. Only a round with no gate.md (a job from before the gate) still gets
  the old step: you run every part once → `rounds/<n>/checks.md`. Quick rounds rely on the builder's `Checks:` line, which
  runs only the slow-test files for its ACs (its `Slow:` line); `/factory finish` brings the gate and the full run.
- **Budget:** `next` runs `F usage <id>` before every new build round and asks at 100%.
- **Rework warning:** before the user's 4th requested round (`human_rounds`), or when rounds repeat the same blocker, show one
  line: "round N, X units. Same blocker since rK: <it>. Recommend: approve with human checks / fix the environment / one combined
  rework." Wait for the user's choice.
- **Dev server (UI jobs):** one fixed port per repo in `factory/.dev-port` (first free in 5180-5199, written once). If the user's dev
  server or that port already answers, **reuse it** (`owned: false`); otherwise start project.md's dev command there with
  `run_in_background` (`owned: true`). Keep it across rounds and reworks; stop an owned one at report, failed or cancelled; restart
  on resume if the pid is dead. **Why:** a new port per round is a new browser origin, so the user re-logs-in every round.
- **Slopcheck command:** project.md `Slopcheck command:` when set, else `slopcheck` on PATH (not installed: set `Slopcheck: no`).
  `Slopcheck: no` skips every slopcheck step (baseline, builder, reviewer, gate, report).
- **Notify** at needs-human, report, failed or cancelled: PushNotification (load it with ToolSearch), else on macOS
  `osascript -e 'display notification "<id>: <stage>" with title "factory"'`; elsewhere say it in chat.
- **Lessons:** `factory/lessons.md`, one `<category>: <rule>` per line, deduplicated, max ~50. Categories: security, db, ux, ui,
  code, tests, spec, env, process.
- **Credentials** never go into feature.md, handchecks.md, the board, reports or chat.

## Dashboard

`/factory dashboard` (also `dash`) is only this: no GUARD, no job, no lock; never read it as a feature request. Each repo has its own dashboard. On `/factory dashboard`, on the session's first /factory command and each time you point the user at it: `F dash` prints `{url, port, running}`. `running` true: just say the url. Else start `F serve` with `run_in_background` and say the url (`open` it only on the session's first command; in Orca the user keeps it in a pinned browser tab). The port is the first free one from 9000, kept in `factory/.dashboard-port`; never stop or reuse a port something else holds; never block a job on the dashboard. Details: references/extras.md → Dashboard.
