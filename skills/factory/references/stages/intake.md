# 0 INTAKE

`F job-new <slug> "<title>" <branch>` → id; take the lock. Run the
**grill-me** skill with the user in this main session (subagents can't talk to
the user). **Ask in batches:** one AskUserQuestion call per round holding every
question that doesn't depend on another open one (≤4), recommended answer first.
For UI features include what it looks like and who sees what: a wrong design is
the costliest thing to find late. Look up what the code can answer before the
batch and ask only what remains: decisions, not facts. When that lookup needs more than 1-2 repo files, hand it to one
`Explore` subagent (read-only; it replies with verified file paths and facts, nothing else) instead of grepping here; you
still drive every grill-me question, MoSCoW and decision, and the spec-writer still reads the real code itself in SPEC. Aim for 1-2 rounds. On confirmation write `feature.md` (request
verbatim + `## Decisions`), then the baseline, then
`F board <id> set start_tree='"<T0>"' reviewed_tree='"<T0>"'`.

**Owner away** (Autopilot, a dispatch says the owner is away): no grill-me. Take each decision from the dispatch, else the
recommended option; write each under `## Decisions` marked `(Decided by Claude (autopilot))` and add it to the board with
`F board <id> push human_checks '"Decided by Claude (autopilot): <what and why>"'`, so REPORT lists it in handchecks.md.
Such a job always gets the approver, fast lane or not.

**MoSCoW** (after the grill-me batches, before feature.md is final): write `## MoSCoW` in feature.md with four lists,
`Must`, `Should`, `Could` and `Won't`. Challenge each Must with "does the release fail without it?"; anything that fails
the test moves down. In Autopilot, Claude proposes the split instead of asking and marks the section
`(Decided by Claude (autopilot))`; an issue job (`/factory run`) proposes it from the issue text the same way (REPORT turns
either into a check for the user). A chained phase skips
the question: its tier is its backlog line's tag (`(S)` Should, `(C)` Could, none for an untagged line); write
`## MoSCoW` with the phase under Must and the parent's Won't list. The definitions (the spec-writer and
code reviewer use these too):

- **Must**: the release fails without it. Must is the smallest release that still works.
- **Should**: important, but not launch-blocking.
- **Could**: nice if scope allows.
- **Won't**: explicitly out of scope for now; written down so nobody re-proposes it.

**Baseline:** before any edit, run each check command → `baseline.md` (pass/fail, failing test names). With `Slopcheck: yes`
also the slopcheck command with `baseline . --out=factory/jobs/<id>/slopcheck --no-clones`. Only failures new against baseline
count.

**Fast lane** (Autopilot only): add a line `Lane: fast` to feature.md when the request only changes UI, copy, tests,
docs or plain helpers and touches nothing risky (auth, data, migrations, money, config, scripts, dependencies). Then
`F next` skips the spec-writer and you write a short spec.v1.md yourself (its ACs from the Must items only). When unsure, leave it out. Never with `Ownership: yes`, and never when the request touches a project.md `Model flows:` path. A diff that turns
out risky still goes the full way: the reviewers and the approver come back on their own.

**Ownership job** (opt-in, cleanup or refactor only): only when the user's own words ask to clean up, refactor or
restructure code with no new behaviour, add one grill-me question: "Run this as an ownership job? The builder may
restructure inside <area> beyond the smallest diff; it costs more tokens and changes more lines." On yes, add
`Ownership: yes` to feature.md. Never for a feature, bug fix or UI change, never for a chained phase, and never decided by
Claude in Autopilot. An ownership job never takes the fast lane.

**Chained phase** (Autopilot, started by the chain after the user merged the parent's PR): no grill-me. Write feature.md
from the backlog line, the parent's spec `## Phases` entry and the parent feature.md's Decisions and Answers, under
`## Request (chained from <parent id>)`. Any question that would need the user goes to the report as a
`Decided by Claude (autopilot)` check. GUARD and the branch from a fresh origin/development run as usual, so the merged
phase is in the base. If `start-branch` reports uncommitted changes, stop the chain and tell the user (never `--carry`
unattended).
