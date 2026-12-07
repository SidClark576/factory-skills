# GUARD (`/factory <feature>`)

- Not a code change → answer directly, no job.
- A change you can say in one sentence that touches one or two files (a typo, copy, a one-line fix) → say the
  everyday flow in CLAUDE.md costs far less and ask once: everyday flow / factory anyway. If they pick the factory, set `size_ok=true`
  right after `F job-new` so the spec's S gate does not ask again.
- **The factory makes the job's branch itself** (the user's policy: always from development, never main). Pick a slug
  (lowercase, dashes, from the request) and a kind: `fix` for a bug fix, `chore` for upkeep, else `feat`. Run
  `F start-branch <slug> <kind>`:
  - First it restores **tool-owned noise** to HEAD: a tracked file a tool rewrites by itself (fctl.py `TOOL_PATHS`:
    Trail's hook scripts, `.cursor/hooks.json`, `next-env.d.ts`, plus project.md `Tool-owned paths:`), or a file whose
    only changes sit inside a tool fence (`<!-- trail:start -->`…`<!-- trail:end -->`,
    `<!-- BEGIN:nextjs-agent-rules -->`…`END`). A file with any change outside a fence, and every untracked or new file,
    is left alone. `restored` lists what it put back: say it in one line ("Restored tool-owned files: …"). `F snapshot`
    leaves the same noise out of every job tree, so a Trail rewrite mid-job never reaches the diff, the reviewers or the commit.
  - `ok` → it fetched origin/development and switched to `<kind>/<slug>` (`-2` on a name clash). Use that `branch` in
    `F job-new`. Say the branch in one line.
  - exit 3 `dirty` → uncommitted changes besides tool-owned noise: ask (AskUserQuestion) **carry them onto the new branch** (rerun with
    `--carry`; list them in feature.md under `## Pre-existing changes`, they sit inside T0 so reviewers never see them)
    or **stop** (the user commits or stashes them; never stash or discard for them).
  - exit 2 → show `why` and stop. An open job in this checkout, a failed fetch, a base other than development, or no
    origin/development: tell the user; never create development or branch from main.
  - Exception: the user is already on a feature branch made for this very job (they say so, or a resumed intake) →
    keep it; `F job-new` still refuses base branches.
