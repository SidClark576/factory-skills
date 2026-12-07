**/factory review [path|branch].** Read-only: no job, no spec, no board entry,
no source edits. Make `factory/reviews/<YYYY-MM-DD-HHMM>/` (use `F now` for the time). A diff over ~4,000 changed lines: ask the user to narrow
it (a path or a branch range) before spending reviewers on it.

- No arg: write the current uncommitted diff to `<dir>/diff.patch` (git diff HEAD plus new untracked files via `git diff --no-index /dev/null <file>`). Empty → say so and stop.
- A branch: `git diff <base>...<branch> > <dir>/diff.patch`.
- A file path (plan, PRD, doc): the target is that file. uiux runs only if it describes UI.
For a diff, uiux auto-passes with no UI and reuses a running dev server (ask
before starting one). Spawn the reviewers in parallel with `target:`, `out:`,
no `spec:`; add `factory-database` (model `opus`, as in every job) when the diff touches migrations, `supabase/` or `.sql` files. Write `<dir>/summary.md`: each verdict, blocking IDs, top notes.
