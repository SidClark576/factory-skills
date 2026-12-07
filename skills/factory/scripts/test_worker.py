#!/usr/bin/env python3
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
HOME = Path.home() / ".claude"
sys.path.insert(0, str(Path(F).parent))
import fctl  # noqa: E402
AGENTS, SKILL = fctl._agents_dir(), fctl.SKILL_DIR  # what worker-brief reads: ~/.claude/agents, else the bundled copies


def setup(project, rounds=None):
    root = Path(tempfile.mkdtemp(prefix="factory-worker-"))
    sh = lambda *a: subprocess.run(a, cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    sh("git", "init", "-q", "-b", "feat/x")
    sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
    (root / ".gitignore").write_text("/factory/\n"); (root / "a.ts").write_text("a\n")
    sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
    jd = root / "factory/jobs/001-x"
    (jd / "rounds/1").mkdir(parents=True)
    (root / "factory/project.md").write_text("Slopcheck: no\n" + project)
    (jd / "feature.md").write_text("# x\n"); (jd / "baseline.md").write_text("")
    (jd / "spec.v1.md").write_text("## Size\nM\n")
    t0 = sh("git", "write-tree")
    job = {"id": "001-x", "stage": "build", "ui": False, "start_tree": t0, "reviewed_tree": t0, "tokens": 0,
           "rounds": rounds or [{"n": 1, "kind": "factory"}]}
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
    return root


def f(root, *a):
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def board(root):
    return json.loads((root / "factory/board.json").read_text())["jobs"][0]


def builder_entry(root):
    rc, out = f(root, "next", "001-x")
    nx = json.loads(out)
    assert rc == 0 and nx["do"] == "spawn", out
    return nx["agents"][0]


root = setup("")
e = builder_entry(root)
assert "worker" not in e and e["agent"] == "factory-builder", e

root = setup("Builder agent: claude\n")
assert "worker" not in builder_entry(root)

root = setup("Builder agent: cursor\nBuilder model: grok-4.6\nAgents: persistent\n")
e = builder_entry(root)
assert e["worker"] == {"agent": "cursor", "model": "grok-4.6", "cmd": "worker-brief 001-x builder"}, e
assert "resume" not in e and "record" not in e, e

root = setup("Builder agent: Codex   (cheaper)\n")
assert builder_entry(root)["worker"]["agent"] == "codex" and builder_entry(root)["worker"]["model"] == ""

root = setup("Builder agent: cursor\nBuilder model: grok-4.6\n")
rc, out = f(root, "worker-brief", "001-x", "builder")
w = json.loads(out)
brief = Path(w["brief"])
text = brief.read_text()
assert rc == 0 and brief.is_absolute() and brief.parent == root.resolve() / "factory/jobs/001-x/briefs", w
assert (SKILL / "agent-rules.md").read_text().strip().replace("~/", str(Path.home()) + "/") in text
body = (AGENTS / "factory-builder.md").read_text().split("\n---\n", 1)[1].strip()
assert body.replace("~/", str(Path.home()) + "/") in text
assert "name: factory-builder" not in text and "~/" not in text
assert f"out: {root.resolve()}/factory/jobs/001-x/rounds/1/build.md" in text, text[:600]
if (HOME / "skills/test-driven-development/SKILL.md").exists():  # companion skills are optional: a brief names the installed ones
    assert "skills/test-driven-development/SKILL.md" in text and "skills/systematic-debugging/SKILL.md" in text and "ponytail/SKILL.md" in text
else:
    assert "`test-driven-development`: not installed, skip it" in text
assert "superpowers/" not in text
assert w["start"] == ("orca orchestration worker-start --environment local --worktree current --agent cursor --model grok-4.6"
                      f" --task-title 'factory 001-x builder r1' --spec-file {brief}"), w["start"]
assert board(root)["rounds"][0]["builder_agent"] == {"agent": "cursor", "model": "grok-4.6"}, board(root)

root = setup("Fallback agents: builder=codex:gpt-5.6-terra, code=cursor\n")
rc, out = f(root, "worker-brief", "001-x", "code", "--fallback")
w = json.loads(out)
assert rc == 0 and "--agent cursor --task-title" in w["start"], w
assert (AGENTS / "factory-code.md").read_text().split("\n---\n", 1)[1].strip()[:200].replace("~/", str(Path.home()) + "/") in Path(w["brief"]).read_text()
assert "builder_agent" not in board(root)["rounds"][0]
rc, out = f(root, "worker-brief", "001-x", "builder", "--fallback")
assert "--agent codex --model gpt-5.6-terra" in json.loads(out)["start"], out
assert board(root)["rounds"][0]["builder_agent"] == {"agent": "codex", "model": "gpt-5.6-terra"}
rc, out = f(root, "worker-brief", "001-x", "security", "--fallback")
assert "--agent codex --task-title" in json.loads(out)["start"], out
rc, out = f(root, "worker-brief", "001-x", "approver", "--fallback")
assert "--agent codex" in json.loads(out)["start"] and "out: " in Path(json.loads(out)["brief"]).read_text(), out

root = setup("")
rc, out = f(root, "worker-brief", "001-x", "builder")
assert rc == 2 and "Builder agent" in out, out
rc, out = f(root, "worker-brief", "001-x", "foo", "--fallback")
assert rc == 2 and "no role foo" in out, out

root = setup("Builder agent: cursor\n")
(root / "a.ts").write_text("b\n")
(root / "factory/jobs/001-x/rounds/1/build.md").write_text("## Changes\na.ts — b\nChecks: lint=pass test=pass build=n/a\n")
assert f(root, "build-done", "001-x")[0] == 0
assert board(root)["rounds"][0]["builder_agent"] == {"agent": "cursor", "model": ""}, board(root)["rounds"][0]
root = setup("")
(root / "a.ts").write_text("b\n")
(root / "factory/jobs/001-x/rounds/1/build.md").write_text("## Changes\na.ts — b\n")
f(root, "build-done", "001-x")
assert board(root)["rounds"][0]["builder_agent"] == {"agent": "claude", "model": "opus"}, board(root)["rounds"][0]

root = setup("Builder agent: cursor\n", rounds=[{"n": 1, "kind": "factory"}])
j = board(root); j["attempts"] = {"builder-1": 2}
(root / "factory/board.json").write_text(json.dumps({"jobs": [j]}))
nx = json.loads(f(root, "next", "001-x")[1])
assert nx["do"] == "escalate" and "builder (cursor) returned no output twice" in nx["reason"], nx
print("ok")
