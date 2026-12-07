# Commands: index

For a command other than `/factory <feature>`, read only its file.

- `commands/init.md`: /factory init [--machine-only|--project-only] [--project-agents] [--force] (machine setup + repo bootstrap).
- `commands/next.md`: /factory next (backlog, Autopilot chain).
- `commands/rework.md`: /factory rework <id> [--quick] <note>.
- `commands/finish.md`: /factory finish <id>.
- `commands/ship.md`: /factory ship <id> [--checks-done] (Autopilot ship included): a factory-shipper subagent runs `F ship-run <id>`;
  you answer only its questions.
- `commands/approve.md`: /factory approve <id> <reason>.
- `commands/handchecks.md`: /factory handchecks <id>.
- `commands/resume.md`: /factory resume <id> and auto-resume.
- `commands/cancel.md`: /factory cancel <id>.
- `commands/review.md`: /factory review [path|branch].
- `commands/audit.md`: /factory audit.
- `commands/wt.md`: /factory wt <slug> and /factory wt drop <slug>.
- `commands/run.md`: /factory run [issue-number].
- `commands/archive.md`: /factory archive.
- `commands/dashboard.md`: /factory dashboard.
- `commands/gates.md`: F gates.
- `commands/escaped.md`: /factory escaped <id> <what broke>.
