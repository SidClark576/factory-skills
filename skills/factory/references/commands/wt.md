**/factory wt <slug>.** (A worktree made in Orca's "+" works too: `F adopt` links its factory/ and .env files; start-from `origin/development`. `scripts/fjob "<feature>" [slug]` makes one and starts `/factory <feature>` in it.) A second checkout so a new job can run while another is shipping (rule 5 allows one job per checkout).
Run `F wt <slug>` in the main checkout (not inside a worktree, not in `.claude/worktrees/`). It makes
`~/.factory-worktrees/<repo>/<slug>` from `origin/development`, detached, with `factory/` linked to this checkout's (same
board, jobs and numbering, nothing to copy back), `node_modules` cloned copy-on-write (a link breaks `next dev`), the repo's
ignored `.env*` files linked (never copied or read) and any files named in project.md's optional `Worktree links:` (comma-separated,
relative; files only, a linked folder would escape a `dir/` ignore). `F wt`, `F adopt` and `scripts/fjob` also seed
`.claude/settings.local.json` from `launch/settings.json` (lean launch: `claude` started there skips unused plugins and
connectors), never over an existing one and never in the main checkout; `fjob` seeds it before it starts Claude. At most 2 extra worktrees per repo (disk): a third is refused until one is dropped. Print its `ok`, path and
`notes`; tell the user: `cd <path> && claude`, then `/factory <feature>` there. Nothing else here changes: doctor, the job's
branch (`F start-branch` creates `feat/<slug>` in it), review, report and ship run as in any checkout, and ship pushes through
the same `no-mistakes` remote (it is shared by every worktree of the repo). Never run a factory job for the main checkout from
inside the worktree.

**/factory wt drop <slug>.** Run `F wt <slug> --drop` in the main checkout (never from inside the worktree). It refuses, with the
reason, when a job of that worktree is still open, a session holds its lock, any file is uncommitted, or a commit is on no
remote branch and not in a merged PR (a merged PR only counts when its head contains the local HEAD: a reused branch name or work
after the merge is refused). Tell the user the reason, never work around it (`git worktree remove --force` is not yours to run).
On success it has removed the worktree, its lock and its local branch (never `development`, `main`, `master` or `develop`);
the main checkout's `factory/` and the job folders stay. Warn the user once: anything else ignored inside the worktree (a real
`.env` copy, local database files) is deleted with it; only the links are safe. `F health` lists worktrees whose PR is merged.
The dashboard shows a "worktree" chip on those jobs and the two commands as copy buttons (open, drop).
