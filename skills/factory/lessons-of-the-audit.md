# Lessons from the job 001/002 audit (2026-10-20)

Cost

1. Cost is calls x context, and the biggest context is the main session (73% of job 002). Shrink the dispatcher first.
2. Never meter by time window alone: bound it (`F usage --since --until`) and count only sessions that ran factory agents.
3. A budget only works if it is sized to the job and checked every wave.
4. Opus is for judgment, not bookkeeping. Pick the model by risk and size.
5. Repeat reviews of an unchanged lens, and two review systems on one diff, are paid twice.
6. The cheapest job is the one that does not run: route small changes to the everyday flow.

Design

7. Put the state machine in code (`F next`), not prose. Prose gets skipped; code can be tested.
8. Agent prompts come from code (`F brief`); agents return one line; the orchestrator never reads reports.
9. Subagents cannot spawn agents or talk to the user, so the main session stays the dispatcher. Keep it thin.
10. Tell the model about every field the code reads (checkpoint, slopgate, preflight rewrite), or the loop repeats forever.

Shipping

11. A renamed GitHub repo still pushes through the redirect but fails no-mistakes' attestation. Compare origin to `gh repo view`.
12. A pipeline fix commit can delete tracked files (Trail migrates repos "wired as graft" the first time a session opens in a fresh worktree). Run `F scope` after every return, not only at gates.
13. The branch diff must equal the job's paths before the pipeline starts, or the review reports files "unverified".
14. No-mistakes works in its own worktree: its commits reach your branch only through `sync`. Do not commit on the branch during a run.

Portability and safety

15. Anything under a gitignored folder has no safety net: `factory/` was deleted once. `F backup` keeps 5 rolling copies.
16. Project specifics live in project.md (tools, models, escalate paths); agents and SKILL.md stay generic; every external tool has a fallback.
17. Verify before claiming: a hand-written number needs a command behind it; run a throwaway-repo test for every new helper.
