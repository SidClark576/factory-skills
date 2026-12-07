**/factory handchecks <id>.** For a `report` or `needs-human` job whose dashboard card says no steps were written (older jobs,
or a report written before the gate existed). No lock needed; no code changes. Write `jobs/<id>/handchecks.md` as in
references/stages/report.md (Verified by Claude, Needs you, After merge; run the checks an agent can first), from report.md /
decision.md, `human_checks` and the job's diff paths (`rounds/<n>/diff.paths`), then `F handchecks <id>` until it prints
`ok: true`. Tell the user to reopen the card.
