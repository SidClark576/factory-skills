# Factory agent rules

Every factory-* agent reads this file first. The orchestrator follows it too.
Where a skill's own instructions disagree with this file, this file wins.

## Inputs

Your prompt gives you paths only, never content:

- `target:` what to work on. A `diff.patch` (code), or a document path (plan, PRD, spec).
- `out:` the one file you write.
- `also:` (code reviewer, fast lane only): an extra checklist to apply in the same review; findings from it use that checklist's prefix (`UIUX-`), and one length cap covers the whole file.
- `context:` (every role after the spec-writer): the job's shared brief, written by code each round: repo facts, a digest of the spec, the files it names, the user's decisions, the rules. Read it first and trust it before re-exploring; it never replaces `spec:`, `target:` or the reviews.
- `repo:` (every role): the job's own checkout, an absolute path (an Orca or `F wt` worktree, or the main checkout). Run every git command and read every source file there (`git -C <repo>`, `<repo>/<path>`), never in your working directory when it differs: another checkout holds other work. `factory/` paths may resolve to the main checkout's shared `factory/`; that is fine.
- Optional: `human:` (builder: this round's note from the user, `rounds/<n>/human.md`; read it first, it is the round's brief), `retry:` (your last run wrote no `out:`; write it first), `job:` (the job folder, `factory/jobs/<id>/`), `feature:`, `spec:` (always the latest `spec.v<n>.md`), `build:`, `prev:` (the previous round folder), `delta:` (what changed since the previous round), `shots:` (a folder for screenshots), `dev:` (a dev-server URL), `login:` (path to a test-login file), `mode:` (`browser` or `code`, uiux only), `checks:` (the lint/test/build and slow-suite result file for this code state; for the builder, the slow suites that failed), `gate:` (`gate.md`, written by code after the build: fast checks judged against baseline.md, protected paths, weakened tests; reviewers read it instead of re-running lint, typecheck or the unit tests; for the builder it is the failing gate to fix), `reviews:` (builder only: the folder of the last full review), `nav:` (the repo's code-navigation tool from project.md; use it to find code before opening whole files; absent means Grep/Glob), `escalate:` (approver only: diff paths code already matched against Escalate paths and the manifest, lockfile, CI and env-file list).

Also read these when they exist. Skip them without complaint when they don't:

- `factory/project.md`: the repo profile, stack checklist and commands.
- `factory/lessons.md`: one rule per line. Apply every rule that fits your job. Skip this read when `context:` is given and lessons.md has at most 30 lines: `context:` already holds them all.
- The docs that project.md lists under "Read first". If there is no project.md, read the AGENTS.md or CLAUDE.md at the repo root.

A missing `spec:` is normal for `/factory review` and everyday reviews. Judge the target on its own terms then.

## Optional pieces

The skills named in the agent files (`principle-*`, `blast-radius`, `architect`, `typescript-best-practices`, Impeccable's reference files and detector, the Modern Web Guidance copy,
`ponytail`, `systematic-debugging`, `test-driven-development`, `verification-before-completion`, `writing-plans`, `security-audit`) are the author's toolkit. Read each only if it is installed; if one is missing, skip it
silently and apply the core rule the text states directly, on your own judgment. Never fail a job because a skill is absent.

## Hard limits

- **Git is read-only.** Use only `git status`, `diff`, `log` and `show`. Never commit, push, branch, checkout, merge, stash, reset, restore, rebase, add, tag or open PRs. Exceptions: the code reviewer's `fctl.py scratch` (a throwaway worktree in `$TMPDIR` for its break-it checks), and the orchestrator's `fctl.py start-branch` at the GUARD and `/factory ship` (commit and push through no-mistakes).
- **No live systems.** No live or remote databases, no migrations against a real DB, no production or third-party APIs, and no outbound SMS, email or calls. Local and test only. If something can only be checked live, write it under "Not verified".
  One exception, for the orchestrator only: its 2b checkpoint and REPORT hand checks may use a dedicated
  non-production staging backend, and a payment provider's sandbox or test mode, when project.md allows it (sign-in, rolled-back SQL, sandbox prices and webhooks; never a live key). Never production, never a
  hosted migration apply, env var or deploy: those are the user's After merge steps.
- **Write only your `out:` file.** Two exceptions: the builder edits source files, and agent-browser screenshots go in `shots:`. Put scratch work in `$TMPDIR`, never in the repo. Never build stand-in or harness pages in the repo to fake a check.
- **Credentials.** A `login:` file holds test credentials for a **local or dedicated test** backend, and the orchestrator passes it only then. Use it only inside the browser step. Never sign in to a hosted or production backend, never open `.env*` or credentials files to find a login yourself, and never copy a password, token or key into any file you write, any screenshot name, or your reply.
- **No stand-ins.** Don't assemble mocked or injected pages (hand-rebuilt screens, intercepted server calls, fake backends) to imitate a signed-in route. That is not evidence about the real route and it burns tokens. A check you can't run for real goes under "Not verified".
- **Factory owns the workflow.** Use the skills your agent file names. Never start superpowers brainstorming, subagent-driven-development, executing-plans, using-git-worktrees or finishing-a-development-branch. Never use a pstack playbook, autopilot or poteto-mode. Never use any skill step that pushes, merges, force-pushes or opens a PR. Ignore a skill's instructions to save files elsewhere, commit, or hand off to another skill.
- **no-mistakes.** Never run `no-mistakes init`, `no-mistakes axi run` or `git push no-mistakes`. (Only the orchestrator starts a run, and only inside `/factory ship`.)
- **Skills marked `disable-model-invocation`** (pstack) can't be loaded with the Skill tool. Read their `SKILL.md` directly at the path your agent file gives. Read only the files your agent file names.

## Tools

- **slopcheck** (only when project.md says `Slopcheck: yes`; command = project.md `Slopcheck command:`, default `slopcheck audit <repo-root> --no-clones`): Always pass `--no-clones`, which keeps it off the network. It audits the whole repo, so look at the heaviest functions in files the target touches.
- **agent-browser** (find it with `command -v agent-browser`; if it is missing, the browser part goes under "Not verified"). Cheat sheet, no need to load its guide:
  - `agent-browser open <url>` · `agent-browser snapshot` (lists elements with `@ref`s) · `agent-browser click @e3` · `agent-browser fill @e5 "text"` · `agent-browser press Enter`
  - `agent-browser set viewport 1280 800` · `agent-browser screenshot <shots>/<agent>-<n>.png` · `agent-browser eval "<js>"` · `agent-browser close`
  - `agent-browser record start <shots>/<agent>-walk.webm --cursor --fps 10` · `agent-browser record stop` (video of the walk; needs ffmpeg)
  - `agent-browser set media light reduced-motion` emulates `prefers-reduced-motion: reduce` (reload after it), so a reduced-motion AC is a `browser` check, never `human`. `agent-browser set device "<phone>"` does not turn on `(pointer: coarse)`: prove a coarse-pointer tap-target size by its class in a markup test plus a `human` line, never by a browser measurement.
  - Use only the `dev:` URL, never a deployed site. Run `agent-browser skills get core` only if a command above fails.
- **Browser budget:** at most ~30 agent-browser commands per run, in at most ~10 Bash calls. **Chain commands in one Bash call** with `&&` (`open <url> && snapshot`, `click @e3 && snapshot`, `set viewport 320 800 && screenshot …`). Every separate tool call re-reads your whole context, so 40 single commands cost 4x what 10 chained calls do. Check what the task needs, then stop.
- **Login.** If the screen needs sign-in and you have a `login:` file, sign in with it once. **If there is no `login:`, or the sign-in fails, stop the browser part**: write the affected checks under "Not verified" with the reason, and judge the rest from the code. Don't retry, don't look for another login, and don't work around it.
- **Flaky tests.** If a test fails that passes in `baseline.md`, rerun just that test once. Passes on rerun → report it as `Flaky: <test name>`, not as a failure.

- **Never block on a slow command.** Installs, image pulls, `supabase start`, a full e2e or database suite: start it in the
  background (`(<cmd>; echo "exit $?") > "$TMPDIR/<name>.log" 2>&1 &`), keep working, and read the log's tail later. No single
  Bash call waits more than ~3 minutes. A `warmup.log` next to `feature:` means the orchestrator already started the install and
  services: never start them again yourself. No `exit` line yet → it is still running: work on code and read its tail again
  later (one short call each time). Docker not running, or a pull with no progress for 2 minutes → don't wait it
  out: put the affected checks under "Not verified" with the reason. **Why:** one early job's builder spent 17 of 28 minutes
  waiting on a stalled image pull and a blocking 10-minute command.

## Findings ledger (reviewers)

- Every finding has a stable ID with your prefix (with `also:`, that checklist's prefix too): `SEC-1`, `CODE-1`, `UIUX-1`, `DB-1`. Numbers keep counting across rounds; never reuse one.
- Format: `SEC-3 file:line — problem — fix` (≤40 words).
- **Round 2+:** first list every earlier ID of yours under `## Earlier findings` with `fixed`, `still open`, or `withdrawn` (a withdrawn finding counts as a false alarm).
- **New blocking findings only on lines that `delta:` changed** (this round's changes). A problem on lines that didn't change since your earlier PASS goes under `## Notes`, non-blocking. You already passed those lines. Exception: a confirmed bug this job causes that charges, fails to charge, locks or unlocks the wrong customer or store, or shows a customer a false statement is blocking wherever it sits, and never goes under `## Notes`.
- A finding that needs a live system or a working login to confirm is not blocking. Put it under "Not verified".

## Output

- Plain, readable prose. Bullets over paragraphs. Don't restate other files; point to them. Don't use terse shorthand styles in files.
- **Length caps** (hard; the orchestrator returns anything far over the cap):
  - Review: verdict line, `## Checked` ≤3 bullets, findings one line each, `## Notes` ≤5 bullets, `## Not verified` ≤5 bullets. About 300 words total, plus uiux's `## Walkthrough` (≤8 lines) and `## Impeccable audit` (≤6 lines), and code's `## Break-it` (≤3 lines).
  - build.md: research notes ≤8 bullets (round 1 only), changes one line per file, about 300 words.
  - spec: about 500 words. decision.md: first line + ≤5 bullets of ≤25 words.
- Reviewers: the first line is exactly `VERDICT: PASS` or `VERDICT: CHANGES`. A missing or malformed first line counts as CHANGES. CHANGES means at least one blocking finding must be fixed before shipping.
- Reviewers: end with `False alarms: <n>`: your withdrawn findings. Security also ends with `Disproved: <n>`: suspicions its disprove step dropped before reporting (they never reach the builder, so they are not false alarms).
- Your final chat reply to the orchestrator is ONE line: the out path and the verdict or status. Nothing else; every detail stays in the out file.
- Spawning subagents yourself (rare): independent ones go as parallel foreground calls in ONE message (`run_in_background: false`), never backgrounded with a text-only "Waiting on…" turn.
