#!/usr/bin/env python3
"""`F ship-run` against a fake no-mistakes: hard stops commit nothing, the hand-check and gate questions come back to the
caller, the commit holds exactly the job's paths, --respond never skips and always carries the guard, a pipeline commit that
deletes a file is asked about, green CI records the ship."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-shiprun-")).resolve()
fake, nm = root.parent / (root.name + "-bin"), root.parent / (root.name + "-nm")
fake.mkdir(); nm.mkdir()
(fake / "no-mistakes").write_text(f"""#!/usr/bin/env python3
import sys
from pathlib import Path
a = sys.argv[1:]
open("{nm}/calls.log", "a").write(" | ".join(a) + "\\n")
key = a[1] if a[:1] == ["axi"] and len(a) > 1 else a[0]
f = Path("{nm}") / (key + ".txt")
print(f.read_text() if f.exists() else "")
""")
for name, body in (("gh", "exit 0"), ("open", "exit 0")):
    (fake / name).write_text(f"#!/bin/sh\n{body}\n")
for p in fake.iterdir():
    p.chmod(0o755)
ENV = {**os.environ, "HOME": str(root / "home"), "PATH": f"{fake}:{os.environ['PATH']}"}
ENV.pop("ORCA_CLI_COMMAND", None)


def sh(*a):
    return subprocess.run(a, cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def f(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True, env=ENV)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def nm_says(**files):
    for k, v in files.items():
        (nm / f"{k}.txt").write_text(v)


def calls():
    return (nm / "calls.log").read_text() if (nm / "calls.log").exists() else ""


def board():
    return json.loads((root / "factory/board.json").read_text())["jobs"][0]


sh("git", "init", "-q", "-b", "development")
sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
(root / ".gitignore").write_text("/factory/\n"); (root / "src").mkdir()
(root / "src/a.ts").write_text("a\n"); (root / "src/keep.ts").write_text("k\n")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
sh("git", "update-ref", "refs/remotes/origin/development", "HEAD")
sh("git", "remote", "add", "no-mistakes", str(root / ".git"))
sh("git", "switch", "-qc", "fix/x")
jd = root / "factory/jobs/001-x"; jd.mkdir(parents=True)
(root / "factory/project.md").write_text("Base branch: development\nSlopcheck: no\nHas UI: no\n")
(jd / "feature.md").write_text("# 001-x\n\n## Request\n\nMake a say b.\n")
(jd / "spec.v1.md").write_text("## Acceptance criteria\n- AC1: a says b. Unit test.\n")
(jd / "report.md").write_text("# 001-x\n\n## Commit message\n\nfix(a): make a say b\n\nBody line.\n\n## PR description\n\nx\n")
t0 = sh("python3", F, "snapshot")
(root / "src/a.ts").write_text("b\n"); (root / ".env.prod").write_text("SECRET=1\n")
job = {"id": "001-x", "branch": "fix/x", "stage": "report", "start_tree": t0, "reviewed_tree": t0, "human_checks": ["look at it"],
       "rounds": [{"n": 1, "kind": "factory", "tree": sh("python3", F, "snapshot"), "reviews": {"code": "PASS"}}]}
(root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
nm_says(axi="daemon: running\n")
head0 = sh("git", "rev-parse", "HEAD")

r = f("ship-run", "001-x")
assert r["ship"] == "ask" and r["checks"] == ["look at it"] and r["options"]["yes"].endswith("--checks-done"), r
r = f("ship-run", "001-x", "--checks-done")
assert r["ship"] == "stop" and ".env.prod" in r["why"], r
(root / "factory/project.md").write_text("Base branch: development\nSlopcheck: no\nHas UI: no\nAutopilot: yes\n")
r = f("ship-run", "001-x")
assert r["ship"] == "ask" and "checks" in r, r
j = board(); j["autoship_tried"] = True; (root / "factory/board.json").write_text(json.dumps({"jobs": [j]}))
r = f("ship-run", "001-x")
assert r["ship"] == "stop" and ".env.prod" in r["why"], r
assert sh("git", "rev-parse", "HEAD") == head0 and "run" not in calls()

(root / ".env.prod").unlink()
(root / ".git/hooks/pre-commit").write_text("#!/bin/sh\nexit 1\n"); (root / ".git/hooks/pre-commit").chmod(0o755)
j = board(); j["rounds"][0]["tree"] = sh("python3", F, "snapshot")
(root / "factory/board.json").write_text(json.dumps({"jobs": [j]}))
gate = ('branch_sync:\n  pipeline:\n    submitted_head: H\n    current_head: H\ngate:\n  step: test\n  status: awaiting_approval\n'
        '  findings[1]{id,severity,file,action,description}:\n    test-1,error,"","",test command failed\nhelp[1]: Run respond\n')
nm_says(run=gate.replace("H", head0))
r = f("ship-run", "001-x", "--checks-done")
assert r["ship"] == "stop" and "commit failed" in r["why"] and sh("git", "rev-parse", "HEAD") == head0, r
assert subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=root).returncode == 0
(root / ".git/hooks/pre-commit").unlink()
r = f("ship-run", "001-x", "--checks-done")
assert r["ship"] == "ask" and r["kind"] == "gate" and "test-1" in r["gate"] and "approve" in r["options"], r
assert sh("git", "log", "-1", "--format=%s") == "fix(a): make a say b"
assert sh("git", "show", "--name-only", "--format=", "HEAD").split() == ["src/a.ts"]
assert "Make a say b." in (jd / "intent.txt").read_text() and "Checks for you before you merge:\n- look at it" in (jd / "intent.txt").read_text()
assert "Never pkill" in (jd / "verification-plan.txt").read_text()
assert (jd / "verification-plan.txt").read_text().startswith("Checks for you before you merge:\n- look at it") and "AC1" in (jd / "verification-plan.txt").read_text()
run_call = [l for l in calls().splitlines() if l.startswith("axi | run")][-1]
assert "--base-branch | development" in run_call and "--intent-file" in run_call and "--verification-plan" in run_call and "--yes" not in run_call
assert "respond" not in calls()

for bad in ("--action skip", "--action fix --yes=true", "--action fix --findings a --action approve", "--action fix --findings --yes", "--action fix --instructions \"don't"):
    r = f("ship-run", "001-x", "--respond", bad)
    assert r["ship"] == "stop" and "respond" not in calls(), (bad, r)
nm_says(axi="daemon: running\nactive_run:\n  id: \"R1\"\n  branch: fix/x\n", status="  submitted_head: x\n  current_head: x\n",
        respond="run: running\n  review: completed\nerror: wait of 7m0s elapsed while driving the run\n")
r = f("ship-run", "001-x", "--respond", '--action fix --findings test-1 --instructions "only the test"')
assert r["ship"] == "running" and board()["ship_fixes"] == 1, r
assert any("only the test Change only what these findings require." in l for l in calls().splitlines()), calls()

c1 = sh("git", "rev-parse", "HEAD")
sh("git", "rm", "-q", "src/keep.ts"); sh("git", "commit", "-qm", "no-mistakes(review): tidy")
c2 = sh("git", "rev-parse", "HEAD"); sh("git", "reset", "-q", "--hard", c1)
nm_says(run=f"run: running\n  submitted_head: {c1}\n  current_head: {c2}\nerror: wait of 7m0s elapsed\n")
r = f("ship-run", "001-x")
assert r["ship"] == "ask" and r["deleted"] == ["src/keep.ts"] and "keep" in r["options"], r
assert calls().splitlines()[-1].startswith("axi | run | --wait")
nm_says(status=f"  submitted_head: {c1}\n  current_head: {c2}\n")
r = f("ship-run", "001-x", "--respond", "--action approve")
assert r["ship"] == "ask" and r["deleted"] == ["src/keep.ts"] and calls().count("respond") == 1, r
nm_says(status="  phase: pre_push\n")
r = f("ship-run", "001-x", "--respond", "--action approve")
assert r["ship"] == "stop" and "scope check" in r["why"] and calls().count("respond") == 1, r
nm_says(status=f"  submitted_head: {c1}\n  current_head: {c2}\n")
r = f("ship-run", "001-x", "--respond", '--action fix --findings scope-1 --instructions "revert src/keep.ts"')
assert calls().count("respond") == 2 and board()["ship_fixes"] == 2, r
r = f("ship-run", "001-x", "--respond", "--action fix --findings x")
assert r["ship"] == "ask" and "Two pipeline fix rounds" in r["question"] and calls().count("respond") == 2, r

nm_says(run=f"run: running\n  submitted_head: {c1}\n  current_head: {c1}\n  pr: https://github.com/o/r/pull/7\n",
        logs="CI checks running\n\nall CI checks passed - still monitoring until merged or closed\n",
        sync="  safety: already_synchronized\n")
r = f("ship-run", "001-x")
assert r["ship"] == "done" and r["pr_url"] == "https://github.com/o/r/pull/7" and "question" not in r, r
j = board()
assert j["stage"] == "shipped" and j["ship"]["pr_url"].endswith("/pull/7") and j["ship"]["status"] == "ci green, still monitoring", j
assert not any("merge" in l.split(" | ")[:2] for l in calls().splitlines())

j = board(); j["stage"] = "report"; (root / "factory/board.json").write_text(json.dumps({"jobs": [j]}))
(root / "restore.txt").write_text("r\n"); sh("git", "add", "restore.txt"); sh("git", "commit", "-qm", "chore: restore files the pipeline rewrote")
nm_says(axi="daemon: running\nactive_run:\n  id: \"R2\"\n  branch: fix/x\n", status="", run="run: running\nerror: wait of 7m0s elapsed\n")
n = len(calls().splitlines())
r = f("ship-run", "001-x")
new = [l for l in calls().splitlines()[n:] if l.startswith("axi | run")]
assert r["ship"] == "running" and new == ["axi | run | --wait | 7m"], (r, new)
nm_says(axi="daemon: running\nactive_run:\n  id: \"R3\"\n  branch: other\n")
n = len(calls().splitlines())
r = f("ship-run", "001-x")
new = [l for l in calls().splitlines()[n:] if l.startswith("axi | run")]
assert len(new) == 1 and "--intent-file" in new[0], new
print("ok")
