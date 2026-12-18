#!/usr/bin/env python3
"""Nightly learning: what today's factory jobs taught, as proposals the user approves. launchd runs it at 08:00 Manila, after the user's night shift (a Mac
that was asleep runs it on wake). It lists the review, human, decision, escaped, feature (grill-me decisions) and spec files changed since the last run in
every factory repo; with none it stops (no model call). Otherwise a read-only `claude -p` (Read/Grep/Glob only) reads them
and writes at most 5 proposals to ~/.claude/factory-learn/<date>.md, each naming the file to change, the exact text and
the evidence. Nothing is applied here: the user says "apply factory learning <date> 1,3" in a session.
Run: python3 learn.py [--dry-run]"""
import json, shutil, subprocess, sys, time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from autoresume import repos  # noqa: E402  the same repo list

HOME = Path.home()
OUT = HOME / ".claude/factory-learn"
STATE = OUT / "state.json"
AGENTS = HOME / ".claude/agents"
SKILLS = HOME / ".claude/skills"
NAMES = ("code.md", "uiux.md", "security.md", "database.md", "human.md", "build.md")

PROMPT = """You are the factory's nightly learning pass. Write in plain English (no terse shorthand), as Markdown.
Read the files listed below: review verdicts (code/uiux/security/database.md), the builder's replies (build.md "Review
responses"), human rounds and checkpoints (human.md), approver decisions (decision*.md), escaped bugs (escaped.md), the
user's intake decisions (feature.md) and specs (spec*.md), from today's factory jobs. Also read each listed repo's
factory/lessons.md and factory/project.md, and the agent files in {agents} (factory-spec-writer.md, factory-builder.md,
factory-code.md, factory-uiux.md, factory-security.md, factory-database.md, factory-approver.md).

Read ~/.claude/skills/factory/agent-rules.md (the rules every agent shares; a proposal must not contradict it, or must change it too).
Read ~/.claude/skills/principle-encode-lessons-in-structure/SKILL.md. For every lesson, first ask: could a machine catch
this next time (a lint rule, a test, a gate check in `F gate`, a check command, a field the code reads)? If yes, the proposal
is `Type: check` and you write no prose rule for it. `Type: prose` is only for judgment a machine cannot check.
Find what would have saved a round or caught a bug earlier:
- a blocking finding the builder could have prevented -> a builder checklist line (factory-builder.md), or a repo's lessons.md
  line when it is specific to that repo;
- something a human round, checkpoint or escaped bug caught that the reviewers passed -> a reviewer rule;
- a finding the builder rejected as wrong and the next review agreed -> a reviewer rule that stops the false alarm;
- an ESCALATE that a rule could have settled -> an approver rule;
- an AC the spec got wrong or left out (a wrong route or name, a missing negative or role case, a check planned that could
  not run) that a review, human round or escaped bug caught -> a spec-writer rule (factory-spec-writer.md);
- a decision in today's feature.md that the user also made in another job of the same repo (Glob <repo>/factory/jobs/*/feature.md, the absolute repo path from the file list)
  -> a project.md line (Conventions, or the field it belongs to) so intake stops asking it.
Each arrow says where a prose rule goes. A check goes where the code is: the repo (its lint config, a test, its Check
command), or the factory gate when every repo needs it. You cannot read repo code here, so the job that builds a check
first looks whether one already exists.
Propose only what has evidence: seen in 2+ jobs or rounds, or one escaped bug or human catch. Skip what lessons.md or the
agent files already say, and what an earlier proposal file below already proposed (the user decides those). A prose proposal adds no new file. No new memory layers, no tools. Never quote credentials or .env contents.

Output, nothing else:
# Factory learning {date}
For each proposal (at most 5, best first):
## <n>. <one-line rule>
- Type: check or prose
A check has:
- Where: <absolute repo path>, or "factory gate"
- Check: lint rule, test, gate check or check command, and the real case from the evidence it must fail on
- Run: `/factory <one-line request>` for that repo, or "factory skill change" for a factory gate check
A prose rule has:
- File: <absolute path>
- Change: the exact line(s) to add, and where (after which line), or the exact old -> new text
Both have:
- Evidence: <file paths and the finding ids or quotes>
- Why: one sentence (prose: what makes it impossible to check by machine)
If nothing qualifies, write "No proposals today." and one line on why.

Earlier proposal files:
{earlier}

Files:
{files}
"""


def changed(since):
    """Today's learning inputs, per repo: round files and the job's decisions, newer than `since`."""
    out = {}
    for repo in repos():
        fac, hits = repo / "factory", []
        rounds = [p for p in sorted(fac.glob("jobs/*/rounds/*/*.md")) if p.name in NAMES or p.name.startswith("decision")]
        job = [p for g in ("decision*.md", "feature.md", "spec*.md") for p in sorted(fac.glob(f"jobs/*/{g}"))]
        for p in rounds + job + [fac / "escaped.md"]:
            if p.is_file() and p.stat().st_mtime > since:
                hits.append(p)
        if hits:
            out[repo] = hits
    return out


def main(dry):
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        since = json.loads(STATE.read_text())["ran"]
    except (OSError, ValueError, KeyError):
        since = time.time() - 86400
    now, found = time.time(), changed(since)
    files = "\n".join(f"- {r}/factory/lessons.md\n- {r}/factory/project.md\n" + "\n".join(f"- {p}" for p in ps) for r, ps in found.items())
    if not found:
        print("nothing new since the last run")
    elif dry:
        print(files)
        return 0
    else:
        date = datetime.now().strftime("%Y-%m-%d")
        claude = shutil.which("claude") or str(HOME / ".local/bin/claude")
        dirs = [str(AGENTS), str(SKILLS / "factory"), str(SKILLS / "principle-encode-lessons-in-structure")] + [str(r / "factory") for r in found]  # factory/ only: never the repo root and its .env files
        earlier = "\n".join(f"- {p}" for p in sorted(OUT.glob("20*.md"))[-14:]) or "- none"
        # --tools: only the read tools exist; --strict-mcp-config: no MCP tools (an Obsidian write_note was still there);
        # --restricted: no user hooks or settings, file tools confined to --add-dir; dontAsk: never a prompt that hangs
        try:
            r = subprocess.run([claude, "-p", PROMPT.format(agents=AGENTS, date=date, files=files, earlier=earlier),
                                "--restricted", "--strict-mcp-config", "--tools", "Read,Grep,Glob",
                                "--permission-mode", "dontAsk", "--add-dir", *dirs],
                               cwd=OUT, capture_output=True, text=True, timeout=1800)
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"claude -p did not run: {e}")
            return 1  # state not advanced: tomorrow's run covers today too
        if r.returncode or not r.stdout.lstrip().startswith("# Factory learning"):
            print(f"claude -p failed ({r.returncode}): {(r.stderr or r.stdout)[-500:]}")
            return 1
        dest = OUT / f"{date}.md"
        dest.write_text(r.stdout.strip() + f"\n\n---\nApply: tell Claude \"apply factory learning {date} <numbers>\".\n")
        n = sum(1 for x in r.stdout.splitlines() if x.startswith("## "))
        k = sum(1 for x in r.stdout.splitlines() if x.lower().startswith("- type: check"))
        note = f"{n} proposal{'s' if n != 1 else ''} ({k} check{'s' if k != 1 else ''}) in {dest}" if n else "no proposals today"
        if sys.platform == "darwin" and shutil.which("osascript"):
            subprocess.run(["osascript", "-e", f"display notification {json.dumps(note)} with title \"factory learning\""],
                           capture_output=True)
        print(note)
    if not dry:
        STATE.write_text(json.dumps({"ran": now}))
    return 0


if __name__ == "__main__":
    sys.exit(main("--dry-run" in sys.argv[1:]))
