#!/usr/bin/env python3
import json, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
AGENTS = "# Rules\n\nKeep it short.\n\n<!-- trail:start -->\nold trail text\n<!-- trail:end -->\n\n<!-- BEGIN:nextjs-agent-rules -->\nold next text\n<!-- END:nextjs-agent-rules -->\n"
TRACKED = {".trail/hook.cjs": "v1\n", ".cursor/hooks/trail-hooks.cjs": "v1\n", "next-env.d.ts": "v1\n", "AGENTS.md": AGENTS,
           "src/app.ts": "app\n", "tools/gen.txt": "v1\n"}


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def setup(extra=""):
    tmp = Path(tempfile.mkdtemp(prefix="factory-noise-"))
    origin, repo = tmp / "origin.git", tmp / "repo"
    sh(tmp, "git", "init", "-q", "--bare", "-b", "main", str(origin))
    sh(tmp, "git", "clone", "-q", str(origin), str(repo))
    for k, v in (("user.email", "t@t"), ("user.name", "t")):
        sh(repo, "git", "config", k, v)
    for p, text in TRACKED.items():
        (repo / p).parent.mkdir(parents=True, exist_ok=True)
        (repo / p).write_text(text)
    sh(repo, "git", "add", ".")
    sh(repo, "git", "commit", "-qm", "init")
    sh(repo, "git", "push", "-q", "origin", "HEAD:main", "HEAD:development")
    (repo / "factory").mkdir()
    (repo / ".git/info/exclude").write_text("/factory/\n")
    (repo / "factory/project.md").write_text("Base branch: development\n" + extra)
    (repo / "factory/board.json").write_text('{"jobs": []}')
    return repo


def start(repo):
    p = subprocess.run([sys.executable, F, "start-branch", "t", "feat"], cwd=repo, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def snap(repo):
    return subprocess.run([sys.executable, F, "snapshot"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


repo = setup()
clean = snap(repo)
for p in (".trail/hook.cjs", ".cursor/hooks/trail-hooks.cjs", "next-env.d.ts"):
    (repo / p).write_text("rewritten by a tool\n")
assert snap(repo) == clean, "a snapshot must not carry tool-owned changes"
code, out = start(repo)
assert code == 0, out
assert sorted(out["restored"]) == [".cursor/hooks/trail-hooks.cjs", ".trail/hook.cjs", "next-env.d.ts"], out
assert (repo / ".trail/hook.cjs").read_text() == "v1\n"

repo = setup()
clean = snap(repo)
(repo / "AGENTS.md").write_text(AGENTS.replace("old trail text", "new trail text\nmore").replace("old next text", "new next"))
assert snap(repo) == clean
code, out = start(repo)
assert code == 0 and out["restored"] == ["AGENTS.md"], out
assert (repo / "AGENTS.md").read_text() == AGENTS

repo = setup()
both = AGENTS.replace("old trail text", "new trail text").replace("Keep it short.", "Keep it short. Mine.")
(repo / "AGENTS.md").write_text(both)
code, out = start(repo)
assert code == 3 and out["restored"] == [] and any("AGENTS.md" in d for d in out["dirty"]), out
assert (repo / "AGENTS.md").read_text() == both

repo = setup()
(repo / "src/app.ts").write_text("my edit\n")
(repo / ".trail/hook.cjs").write_text("rewritten\n")
code, out = start(repo)
assert code == 3 and out["restored"] == [".trail/hook.cjs"] and out["dirty"] == [" M src/app.ts"], out
assert (repo / "src/app.ts").read_text() == "my edit\n"

repo = setup()
(repo / ".claude/hooks").mkdir(parents=True)
(repo / ".claude/hooks/trail-new.cjs").write_text("untracked\n")
code, out = start(repo)
assert code == 3 and out["restored"] == [], out
assert (repo / ".claude/hooks/trail-new.cjs").read_text() == "untracked\n"
sh(repo, "git", "add", ".claude/hooks/trail-new.cjs")
code, out = start(repo)
assert code == 3 and out["restored"] == [], out
assert (repo / ".claude/hooks/trail-new.cjs").read_text() == "untracked\n"

repo = setup("Tool-owned paths: tools/gen.txt, other/*.json\n")
(repo / "tools/gen.txt").write_text("regenerated\n")
code, out = start(repo)
assert code == 0 and out["restored"] == ["tools/gen.txt"], out

print("ok")
