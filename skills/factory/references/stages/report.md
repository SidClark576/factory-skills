# 5 REPORT

**First, do every hand check you can yourself.** Go through the approver's `Needs you:` lines, the `human` ACs and the
spec's verification plan. Run each one an agent may run: a functional AC on the dev server or staging (rolled-back SQL
on staging only where project.md allows it, or lessons.md records the grant), a screen at each width with agent-browser (screenshot paths), a diff
read, and clean-up of stray files. Record each as a `## Verified by Claude` line with its proof. A `human` AC whose `needs:`
says `staging (Claude runs it at report)` is yours to run, following its `observe:` and `isolate:` clauses; it is not a `human_checks` entry unless it cannot run or fails. Every one must end up in exactly one place: a `Verified by Claude` line with proof, or, if
you cannot run it or it fails, a Needs you check with the reason or the failure (a failure: also offer `/factory rework <id> --quick
<what failed>`). None may be left out. A `Verified by Claude` line with words but no proof (a command and its output, a screenshot path) does not
count: attach the proof or move the check to Needs you. Only these stay with the user:

- **Needs you** (`human_checks`, ticked in the dashboard, blocks ship): a real phone, touch, camera or another browser;
  a business or product decision; reading a migration that is not additive (the approver names it); anything you
  tried and could not do (say why).
- **After merge** (not ticked, does not block ship): deploy steps on live systems, such as applying a migration to
  the hosted database, setting an env var or secret, deploying functions, or third-party config. Never do these yourself.
Never list "CI green" (ship waits for green CI itself) or a check you already ran.
A feature.md `## MoSCoW` marked `(Decided by Claude (autopilot))` (an Autopilot or issue job) adds a `Decided by Claude (autopilot): MoSCoW split in feature.md` check to `human_checks`.
Each `Decided by Claude (autopilot)` entry is a Needs you check: its steps say where the choice is written (feature.md or
decision.md) and what was decided; `Expected:` the choice is acceptable; `Do not tick if` you would have chosen otherwise
(then `/factory rework <id> --quick <your choice>`).
Reuse `gate.md` and `slow-checks.md` (or `checks.md` in a round without them) if `F snapshot` still equals `rounds[n].tree`, else rerun the full checks (slow suites included). Run the slopcheck delta. Count commits
behind: `git rev-list --count HEAD..origin/<base>` (as of the last fetch; say so). `F usage <id>` (real cost and minutes).
**Change map** (spec `Size` M or L, a job that changes code; S jobs skip it): first, before the checks, spawn one
`general-purpose` subagent (model sonnet) in the background, so it runs while you check. Give it `target:` the job's diff
(`git diff <start_tree>` plus untracked files, in a scratch file), `nav:` and the job folder. It reads
`~/.claude/skills/walkthrough/skill.md` and its `references/html-patterns.md`, does the research itself (no subagents: the
changed files and their direct callers only), never opens a browser, and keeps only the nodes that exist (the skill's
5-node minimum and "always" rules don't apply here). It writes two files, both under `factory/jobs/<id>/` (gitignored, never the
repo root):
- `walkthrough.html`: the walkthrough skill's page for the area the job touched, topic = the job's title, each node the
  job added labelled `(new)`, each it changed `(changed)`. The dashboard's report card opens it ("Architecture map").
- `diagram.md`: the PR comment. A `## How this change fits` heading, one plain sentence, then one ```` ```mermaid ````
  `flowchart LR` block: at most 15 nodes; subgraphs by layer (UI, API, lib, database); `classDef new`, `changed` and
  `context` with distinct fills; quoted labels; plain `-->` arrows. Only file, route, function and table names: never a
  secret, env value or row of data.
Wait for it before writing report.md, at most 10 minutes. If it fails or times out, ship without it and write
`change map not made: <why>` under `## Not verified`.
Write `report.md` (the user reads it in the dashboard: **at most ~150 words** in project.md's `Report style:` (`terse` = fragments,
no filler), except the commit message and PR description, which are normal prose because they become public text). Real markdown: a blank line after every heading and before every list, one `## ` heading per section as below
(the template is compact; your file is not). `F handchecks <id>` formats report, handchecks, decision and diagram files for you:

```
# <id> — <title>
## Result        APPROVE (or override: <reason>) · rounds (factory+quick+human) · lint/test/build · erosion a→b · cost X M units · N min · behind <base> by N
## Done          3-6 fragments of what changed. Per AC: ✓ <proof> (Claude-checked counts) or "needs you".
## Needs you     one imperative line each, e.g. "AC2: tap Scan on a real phone". Same text as board.human_checks. "none" if empty.
## After merge   one line each, deploy steps in order. Omit if none.
## Second opinion  only with board.second_opinion: provider and model, and its MINOR lines (SERIOUS ones went to a fix round),
                 or "No second opinion: <status>"
## Risks         0-3 fragments
## Not verified  0-3 fragments
## Commit message   normal prose, Conventional Commits, matching the repo's style
## PR description   normal prose: summary, test plan (what ran, what didn't), risks
## Issue         only when board.issue is set: the issue URL; the PR text (target `development`) whose body ends with `Closes #<n>`;
                 and a ready-to-paste issue comment, normal prose: what changed, how it was checked, what needs the user. The user pastes it.
```

**handchecks.md** (always, also at escalate; `F next` will not finish the report or the needs-human step without it), three parts in this order:

1. `## Verified by Claude`: one `- ` line per check you ran: what, how, proof (a command and its result, or a screenshot
   path such as `rounds/3/shots/checkpoint-320.png`).
2. One `## n. title` per `human_checks` entry (at escalate, one per thing the user must verify before approving), each with:
   - numbered steps the user can follow cold: the exact URL, command or file to open (real paths from the diff), what to click or type;
   - an `Expected:` line: what they should see;
   - a `Do not tick if …` line: when to stop;
   - say if a step needs a deploy, a login or a test account; never put a credential in it.
3. `## After merge` (only if there are deploy steps): numbered steps, in order, with the exact command, dashboard page or
   setting, and how to confirm each worked. Names of env vars only, never their values.
Add a last `## Clean up` section if any step asks them to edit code. Run `F handchecks <id>` until `ok: true`. The dashboard shows
it above the tick boxes, so the user never has to ask what to do.
Append lessons (repeated findings, environment blockers, escalation causes). Stop an owned dev server, release the lock, stage
`report`, notify, and tell the user in one line: id, how many checks Claude did, how many need them, and "open the dashboard,
review the report, press Done" (then `/factory ship <id> --checks-done`, or `/factory ship <id>` when nothing needs them).
