# 3 REVIEW

`F next` picks the reviewers: security, code, uiux only when the delta touches UI (`Has UI: yes` and a UI path or
`*.tsx|jsx|vue|svelte|css|html`), database when it touches migrations, `supabase/`, `prisma/`, `drizzle/` or `.sql`. uiux gets
`mode: browser` only for a `browser` AC that preflight marked ready; otherwise `mode: code` (no browser; it lists browser checks
under "Not verified"). After the wave, `F review-done <id>` does autopass, verdicts, false alarms and `reviewed_tree`. For each
role in its `resend`, send the review back once with its problem ("shorten to the cap, keep every finding ID" / "list your findings
with IDs"), then `F review-done` again; a second bad file counts as CHANGES. Show findings to the user only with
`grep -E '^(SEC|CODE|UIUX|DB)-' <file>`.
**Slopcheck gate** (all PASS, `Slopcheck: yes`): `F slopgate <id>` (`F next --auto` runs it) runs the slopcheck command with
`delta factory/jobs/<id>/slopcheck/<repo>.json . --no-clones` and sets `rounds.<n-1>.slopgate` to `OK` or `WORSE` (blocking: another fix round or needs-human).
**Slow suites:** `F next` then returns `run slow <id> --wait` until `rounds/<n>/slow-checks.md` exists (each call waits up
to 9 minutes; run it with `run_in_background` when the suites are long) and never spawns the approver before it. `SLOW: FAIL`
(a failure new against baseline.md, after one rerun) is blocking like a CHANGES review: a builder fix round with the file as `checks:`, or
needs-human at the cap. `SLOW: ERROR` means the runner itself crashed: `F next` asks. A new round stops the old round's slow run. Only a round with no gate.md gets the old step
instead: run every part of `Check command` once, slow suites included → `checks.md`.
**Escalate paths:** a diff touching project.md's `Escalate paths` always reaches the approver's `escalate:` line and the report.
