# /factory fallback: running a job without Claude

Use this when Claude is out (plan limit) or the owner types `/factory …` in Cursor, Codex or another agent that is not
Claude Code. You are the orchestrator. The job, its files, its gates and its rules are the same as with Claude; only the
agents differ: every factory role runs as an Orca worker on Cursor or Codex instead of a Claude Code subagent.

`F` = `python3 ~/.claude/skills/factory/scripts/fctl.py`, run from the repo root.

## What you need

- You run inside Orca (an Orca agent tab or terminal), so `orca orchestration worker-start` can start workers and Orca can
  wake you with their reports. No Orca: stop and tell the owner the fallback needs Orca.
- The repo already has `factory/` (made by a Claude run). Missing: follow `references/bootstrap.md`, asking the owner each
  missing field in chat.

## What you lose against Claude

- The agent files and prompts were tuned on Claude; Cursor and Codex follow them less exactly. Expect more fix rounds
  and read each report's first lines with care.
- Slower: each role is a separate Orca worker that starts cold (minutes each), not a subagent.
- No AskUserQuestion, Skill tool, subagents, SendMessage, Workflow tool or PushNotification (mapping below).
- `F usage` reads only Claude transcripts, so the job budget does not see Cursor or Codex tokens.
- No persistent agents, no workflow loop, no second opinion: ignore project.md `Agents:`, `Loop:`, `Cursor:` and
  `Second opinion:`.

## Read first

1. `~/.claude/skills/factory/SKILL.md` from "You are the **orchestrator**" to the end: the loop, the files, the board,
   "Every command starts here", "Driving a job" and the must-haves. All of it applies, except the `spawn` row, which this
   file replaces.
2. `~/.claude/skills/factory/agent-rules.md`: its hard limits bind you too.
3. Only the one reference file a step needs: `references/stages/guard.md` at the GUARD of a new job; the file in the
   `read` field whenever `F next` prints one; `references/commands/<command>.md` for a command other than `/factory <feature>`.

## Claude Code features, translated

| SKILL.md says | You do |
|---|---|
| a skill (`grill-me`, `test-driven-development`, `ponytail`, …) | read its SKILL.md (`~/.claude/skills/<name>/SKILL.md`, or `~/.claude/plugins/cache/*/<plugin>/*/skills/<name>/SKILL.md`) and follow the parts that fit |
| AskUserQuestion | ask in chat: the question, numbered options, recommended first; end your turn and wait for the answer |
| the Agent tool, SendMessage | an Orca worker (the spawn steps below) |
| `run_in_background` | `(<cmd>; echo "exit $?") > <log> 2>&1 &`, then read the log's tail later |
| PushNotification | `osascript -e 'display notification "<id>: <stage>" with title "factory"'` |
| "/compact is safe now" | skip it |

## The loop

After doctor, the lock and the stamp (SKILL.md "Every command starts here"), repeat `F next <id>` until it says `done`,
doing exactly what each `do` says, as in SKILL.md's table. For `spawn`:

1. If `warn` is set, tell the owner in one line.
2. For each entry in `agents`, run `F worker-brief <id> <role> --fallback`. It writes a self-contained brief
   (agent-rules.md, `~/.claude/agents/factory-<role>.md`, the entry's input fields, the role's skill files by absolute path)
   to `factory/jobs/<id>/briefs/<role>-r<n>.md`, records `builder_agent` for a builder, and prints
   `{brief, agent, model, start}`. Ignore the entry's `prompt`, `model`, `resume`, `record`, `cursor`, `second` and
   `worker` fields.
3. Run every `start` command, all from one shell command when there are several. Each starts an Orca worker in this
   checkout (`--worktree current`) on the agent and model project.md names.
4. End your turn. Orca wakes you with each worker's `worker_done` or escalation; keep ending your turn until every worker
   you started has reported. A headless run that cannot be woken (such as `codex exec`) blocks instead on
   `orca orchestration check --wait --types worker_done,escalation --timeout-ms 540000`, running `F lock touch …` between
   calls. Until then never run `F next` or `F attempt` (it would start a second worker on the same role). Never edit the
   out file a worker was to write.
5. For a builder, approver or spec-writer run `F attempt <id> <role>`: it counts a missing out file. A worker that failed to
   start, escalated or wrote nothing is a missing output: `F next` respawns it once and escalates after two. Tell the owner
   which agent and model it was.
6. Then each `then` entry (`F review-done` handles the reviewers), and `F next` again.

## Which agent runs each role

project.md `Fallback agents:` (optional), `role=agent[:model]` per role, commas or spaces between them. Roles you leave out
keep the default:

```
builder=cursor code=codex security=codex uiux=cursor database=codex approver=codex spec-writer=cursor
```

Example: `Fallback agents: builder=cursor:grok-4.6, code=codex:gpt-5.6-terra`. No model = the agent's own default. The
agent must be one Orca's `worker-start --agent` accepts (cursor, codex, muse, antigravity, …).

## Kept exactly

Every stage and gate: GUARD and the branch from `development`, intake with grill-me and the MoSCoW split, spec,
preflight, build, `F gate` and the slow suites, the UI checkpoint (you look, with agent-browser), every review, the fix-round
cap, the approver, the report with `handchecks.md`. The lock, the "one job per checkout" rule, credentials never in files,
no live systems. Git stays read-only outside `F start-branch` and `/factory ship`, and **you never merge**: `/factory ship`
opens a PR into `development` for the owner to review and merge, and its no-mistakes questions go to the owner in chat.
