**/factory next.** Take the first `- [ ]` line in backlog.md and run it as
`/factory <line>`, a `(S)` or `(C)` MoSCoW tag included (intake as usual; only a chained phase skips the MoSCoW question, stages/intake.md). Empty, missing or malformed backlog: say so and stop. Tick it `- [x] … (<id>)` once the job is shipped (or the user
confirms it landed); `open_jobs` blocks the next phase until then. **Autopilot chain:** after an auto-ship that opened a PR, `F next` on the shipped
job says to wait for that PR's merge (a background poll, never a foreground sleep) and then remind the user to start `/factory <that line>`:
the feature's next phase, not the first backlog line. It never starts it. A job started from a backlog line records `chain_root` and `chain_line`, so phase 3
follows phase 2 and no line is offered twice. `F health` lists a chain still waiting on a merge. A PR closed unmerged, 24 hours without a merge, or a commit-only ship ends the chain: tell the user.
