**/factory ship <id> [--checks-done].** The only place the factory commits or starts a push. `F ship-run <id>` does the
mechanics in code: every precondition in order (doctor problems, stage `report`, hand checks, gh signed in and the
no-mistakes daemon up, `F base` = development, the job's branch and never a base branch, snapshot = the last round's tree,
no tracked `factory/`, an empty index, no secret-looking path and no overlap with feature.md's `## Pre-existing changes`,
`F scope <id> branch`), staging exactly the job's paths and checking the index against them, `ship_started`, the commit with
report.md's `## Commit message` (+ project.md `Commit trailer:`), `intent.txt` and `verification-plan.txt` (when you have not
written them; every human_checks entry also goes at the end of intent.txt, which no-mistakes publishes as the PR's
`## Intent`, and Autopilot puts it first in the plan under "Checks for you before you merge"; the plan ends with the
never-pkill dev-server rule), `F ship-review`'s
args, `F watch`, `no-mistakes axi run --base-branch development --intent-file … --verification-plan …` (or a reattach when the
active run is on the job's branch; a commit already on the branch, such as a later restore commit, is not committed again), `F scope <id> <submitted> <current>` after every head move, green CI read from `axi logs --step ci`, and the
outcome (board `shipped` + `ship`, step durations to ship.log, `F usage`, `F backup`, `axi sync --check`). Each call holds at
most one bounded wait (7 min). It never approves, skips, answers, aborts, merges or passes `--yes`.

**You:** after `F doctor` and the lock (SKILL.md), spawn **factory-shipper** (model sonnet) with the prompt
`Repo: <abs repo root>. Job: <id>. Run: F ship-run <id>` (+ ` --checks-done` when the user passed it). It returns one JSON line.
Between spawns run `F lock touch …`. Each answer below is a new shipper spawn with the command the option names.

| `ship` | You do |
|---|---|
| `stop` | A hard stop (secrets, staged files that are not the job's, tracked `factory/`, the user's own earlier edit, a failed commit hook…): tell the user `why` (and any lists) as written; there is no Yes. The job stays at `report`. Notify, release the lock. |
| `ask` | Put `question` to the user with AskUserQuestion, facts in the question text (the `checks`, `gate` findings, `extra_vs_job`, `deleted`/`tooling`/`outside_job` lists), Yes/No-style options from `options`. Silence, "later" or an unclear answer is No. Log each answer with `F shiplog <id> "<answer and why>"`. Then spawn the shipper with the chosen option's command (fill `<ids>`, `<question id>`, the user's words). An option without a command means stop: leave the run parked, notify, release the lock; `/factory ship <id>` resumes it. |
| `running` | Spawn the shipper again with `F ship-run <id>`. Tell the user one line of progress (`say`). |
| `done` | Say in one line: commit, base branch, outcome; then `notes`, `say`, the PR URL and the preview URL if the repo has one (`gh pr view <n> --json url,comments,statusCheckRollup`: a Vercel bot comment or a check's `targetUrl`; none yet → "preview not ready", never guess), and `after_merge` last under "After you merge, do these:" (never run them). A `question` (the pipeline added commits your local branch lacks) is one more Yes/No: Yes → shipper with `F ship-run <id> --sync`; No → tell the user to run `no-mistakes sync` before any new local commit. Notify, release the lock. |

**Gate questions** (`kind: gate`). A finding is blocking only if it is a defect in the job's own lines (a bug, a security
issue, a failing check); docs wording, tooling residue and anything outside the job's files are parked (shiplog them, name
them in the PR body). Offer first: "fix the blocking ones, park the rest" → `--respond '--action fix --findings <blocking ids>
--ignore <parked ids> --instructions "<the user's words>"'` (ship-run appends the guard "Change only what these findings require.
Do not delete any tracked file. If another file must change, stop and ask."). Then "Approve as is (name the risk)" →
`--respond '--action approve'`, "No, stop here", "Show full findings". Findings the pipeline cannot fix (a deploy
precondition, an environment flag, a production setting) are the user's own action: relay them, never pass their ids to fix.
After fix round 2 ship-run refuses a third: approve as is or stop. Before an approve, ship-run re-runs the scope check; an
open scope question always comes first. A protected-path or unvalidated-work refusal: ask for the reason in the user's words;
approve only with it. Reviewer questions (`kind: question`): the question and its options → `--answer <id> "<their pick>"`.
`kind: failed` → "Rerun once?" (`--rerun`, once per job). `kind: unknown` → show `output` verbatim; "Retry once?".

**Scope creep** (an ask with `deleted`, `tooling` or `outside_job`): list them by group, deletions first; "Keep these
changes?" defaults to No for any deletion or tooling path. No → "Have the pipeline revert them?" Yes → the `revert` option
(only if a scope finding exists to fix); otherwise leave it parked and tell the user the paths. Never approve while one is open.

**Autopilot ship** (project.md `Autopilot: yes`, started by `F next`): the hand-check step is waived (the user's merge is the
final review) and you answer the questions yourself, logging each with `F shiplog`: a gate → fix the blocking ones, park the
rest, at most 2 fix rounds, then approve only if nothing blocking is left, else stop; scope creep with deletions or tooling →
revert, no scope finding → stop; failed → rerun once, then stop; reviewer questions → the reviewer's recommended option,
unless it is about a live system, a protected path, a deletion or a secret (stop); sync → Yes on a clean advance. Still stops
for the user: every hard stop, a protected-path or unvalidated-work refusal, a rejected push, the daemon down, any output it
does not recognise, anything about a live system. Stop = the job stays at `report`, notify, say what waits. After the PR
exists, check `gh pr view <n> --json body` carries the human_checks list; if not, put it in the notification (never edit the PR body).
**Commit-only repos** (`no-mistakes: declined`): ship-run commits and returns `done` with the push left to the user.

**Test command:** a `notes` line about `.no-mistakes.yaml` missing `commands.test` → tell the user in one line and offer to
write it with project.md's test command narrowed to the job's suites, uncommitted (the pipeline reads it only once it is on
`development`). Never change a git remote, never open a PR any other way, never `abort` or `rerun` around a gate.
CI failing after green: the pipeline repairs it on the same PR first; a failure it cannot fix is a new job (`/factory <fix>`).
**Why:** this moves the user's approval from "before the push" to "before the merge of the PR", so the job must be provably
the same code the user read about, nothing else may ride along, and the PR must land on `development`. **Why a script:** done
by hand, ship was 28% of job 110's calls at its highest context (200-229k); the shipper starts small.
