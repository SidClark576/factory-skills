# 2 BUILD

**Builder on another agent** (project.md `Builder agent: cursor|codex`, optional `Builder model:`): the spawn entry carries
`worker`, and the builder runs as an Orca worker in this checkout from a self-contained brief (`F worker-brief`: agent-rules.md,
factory-builder.md, the usual fields, skill files by absolute path). It writes the same `rounds/<n>/build.md`, so
`build-done`, the gate and the reviewers are unchanged. No build.md = a missing builder output (`F attempt`; respawn once,
then escalate naming the agent). The board's `rounds[].builder_agent` ({agent, model}) records who built each round.

**Login:** `F brief` passes `login:` only when `Auth for local checks` is `local` or `test-project`.
**Unexpected files:** `F build-done` lists `unexpected` paths: changed this round but not in build.md's `## Changes`, so someone else
edited. Pause and ask: include it, or stop? If include, `F board <id> push accepted_paths '"<path>"'`. Tell the user at the start
of a build not to edit files while an agent runs. `empty: true` in round 1 → stage `failed`. `left: true` means the builder hit its call
budget (`## Left` in build.md): `F next` asks the user to continue with another build round or review what is there.
