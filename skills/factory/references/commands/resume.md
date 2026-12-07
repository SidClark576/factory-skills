**/factory resume <id>.** For a job `F health` lists as having no session on it. Run the start steps (SKILL.md; the lock rules
hold, so a stale lock still needs the user's OK to take over), then `F next <id>` until it says `done`.
**Auto-resume.** (Orca form: `autoresume.py --emit <repo>` is the `--precheck` of an Orca Automation on the repo's main checkout; it writes
`~/.claude/factory-autoresume/<repo>.next` and exits 0 only when a resume is due. Same rules, own clock per repo; never run both forms on one repo.)
`scripts/autoresume.py` (launchd, every 15 min and on wake; log in `~/.claude/factory-autoresume/`) only REMINDS: a macOS notification
names the job and what to run (`/factory resume <id>`, or a merged chain's `/factory <line>`). It never starts a session. Conditions: an autopilot job whose
session died (no `claude` process had the repo open across two runs 10-40 min apart), idle under 24h, once per stuck state (launchd runs it through
`~/.claude/factory-agent/factory-agent`, the one program with Full Disk Access, since macOS hides ~/Documents from launchd jobs).
The user's `/factory resume <id>` takes over a stale lock only on their own OK.
