**/factory rework <id> [--quick] <note>.** Refuse for a shipped, failed or cancelled job (start a new job `/factory <follow-up>`). Apply the rework warning and budget
rules from SKILL.md first. Write the note to `rounds/<n+1>/human.md`;
`F round-new <id> human|quick` (prints n; sets round, stage and `human_rounds`; quick rounds start with reviews `skipped`), take the lock.
Respawn the spec-writer first (`prev:` → next spec version) only if the note adds,
removes or changes an acceptance criterion or the scope; cosmetic tweaks don't. Then BUILD with the builder `F next` gives (fresh, resumed in persistent mode, or an Orca worker with `Builder agent:`; SKILL.md spawn): `human:` = this round's note (code adds it, the resumed builder too), `prev:` = the previous
round folder (its build.md and human.md), `reviews:` = the folder of the last
round that had a full review (its open findings still apply).

- **Without `--quick`** (round kind `human`): then a full REVIEW. The 2-fix-round
  cap doesn't count rounds the user asks for.
- **With `--quick`** (round kind `quick`): **no reviewers.** After the builder
  returns: `F build-done <id>` (tree, patches, unexpected files, build.md lines; it keeps
  `reviewed_tree` unchanged, so the delta keeps growing),
  and tell the user in one line: the dev URL, the checks result, and "another
  `/factory rework <id> --quick <note>`, or `/factory finish <id>`".
  **Why:** most of job 001's rounds were the user tweaking the design, and each ran
  four reviewers. A quick round costs one builder run.
