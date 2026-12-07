# 4 APPROVE

`F next` spawns `factory-approver` (always fresh). `APPROVE` → REPORT and add its `Needs you:` lines to `human_checks`.
An `ESCALATE` without an allowed `Escalate because:` reason goes back to a fresh approver once (`F next` says so).
`ESCALATE` with one, or a second time, or `MALFORMED` → `needs-human`, `escalated: true`, reason from decision.md, write
`handchecks.md` (stages/report.md), notify.
**Autopilot** (project.md `Autopilot: yes`): `F next` turns a `review` or `missed-problem` escalation into another fix round (the
builder gets decision.md as `approver:`; up to 5 fix rounds), and a `money`, `open-question`, `unsure` or `not-verified` one into REPORT with a
`Decided by Claude (autopilot): …` check for the user. Only the fix cap or a reason-less second ESCALATE stops at needs-human.
