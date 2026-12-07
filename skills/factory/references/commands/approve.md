**/factory approve <id> <reason>.** Only for needs-human jobs. A reason is
required; ask for one if missing. Store it with `F board <id> set override='"…"'`,
then go to REPORT, which lists every open finding ID and human check the user
accepted. The dashboard builds this command (reason box, enabled once every check for the user is ticked); the ticks carry over to the
report's Done button, which gives the `/factory ship <id> --checks-done` command. **Why a reason:** the escalation exists because something wasn't
proven; the report should say who accepted that and why.
