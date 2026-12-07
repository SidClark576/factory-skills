**/factory cancel <id>.** Let running agents finish or stop them from the agents panel before touching files; stop an owned dev
server. Take `T=$(F snapshot)` now: the checkout may differ from the last round's tree (a build in progress, the user's own edits).
Show `git diff --stat <target> $T -- . ':(exclude)factory'` for the target the user picks, and ask: **roll back to the start**,
**roll back to round N**, or **keep the changes**. Paths listed in feature.md `## Pre-existing changes` and any `accepted_paths` are
the user's: exclude them from the rollback and say so. Roll back only after an explicit yes:
`git restore --source=<tree> --worktree -- <the remaining paths>`, then list files that exist now but not in that tree (new files from
the job, minus the user's own) and delete them only after a second yes. Stage `cancelled`, release the lock, notify.
