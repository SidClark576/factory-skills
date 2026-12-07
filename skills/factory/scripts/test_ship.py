#!/usr/bin/env python3
"""Throwaway-repo check for `fctl.py scope` and `backup`: reproduces job 002 (a pipeline fix commit that deleted tooling). Run: python3 test_ship.py"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-ship-"))
home = Path(tempfile.mkdtemp(prefix="factory-home-"))


def sh(*a, check=True):
    return subprocess.run(a, cwd=root, capture_output=True, text=True, check=check).stdout.strip()


def f(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True, env={**os.environ, "HOME": str(home)})
    return p.returncode, p.stdout.strip()


sh("git", "init", "-q", "-b", "development")
sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
for p in (".claude/helpers/hooks.cjs", ".mcp.json", "src/a.ts", "ARCHITECTURE.md", ".gitignore"):
    (root / p).parent.mkdir(parents=True, exist_ok=True); (root / p).write_text("/factory/\n" if p == ".gitignore" else "x\n")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
sh("git", "update-ref", "refs/remotes/origin/development", "HEAD")
(root / "factory/jobs/001-x").mkdir(parents=True)
(root / "factory/project.md").write_text("Base branch:          development (feature branches come from development)\n")
t0 = sh("git", "write-tree")
(root / "src/a.ts").write_text("job change\n")
sh("git", "add", "-A"); t1 = sh("git", "write-tree")
sh("git", "commit", "-qm", "job")                      # the ship commit
job = {"id": "001-x", "stage": "report", "start_tree": t0, "rounds": [{"n": 1, "tree": t1}]}
(root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))

rc, out = f("scope", "001-x", "branch")
assert rc == 0 and json.loads(out)["clean"], out        # branch carries only the job's path
(root / "extra.txt").write_text("leftover\n"); sh("git", "add", "-A"); sh("git", "commit", "-qm", "leftover")
assert json.loads(f("scope", "001-x", "branch")[1])["extra_vs_job"] == ["extra.txt"]

good = sh("git", "rev-parse", "HEAD")
sh("git", "rm", "-q", ".claude/helpers/hooks.cjs", ".mcp.json"); (root / "ARCHITECTURE.md").write_text("reword\n")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "no-mistakes(review): clarify note")   # the incident
bad = sh("git", "rev-parse", "HEAD")
r = json.loads(f("scope", "001-x", good, bad)[1])
assert not r["clean"] and r["deleted"] == [".claude/helpers/hooks.cjs", ".mcp.json"], r
assert ".mcp.json" in r["tooling"] and "ARCHITECTURE.md" in r["outside_job"], r
assert json.loads(f("scope", "001-x", good, good)[1])["clean"]

(root / "factory/jobs/001-x/shots").mkdir(); (root / "factory/jobs/001-x/shots/a.png").write_text("png")
for _ in range(7):
    rc, d = f("backup"); assert rc == 0, d
    time.sleep(1.1)
assert f("backup")[0] == 0 and f("backup")[0] == 0   # same-second repeat must not crash
dirs = sorted(Path(d).parent.iterdir()); assert len(dirs) == 5, dirs               # rolling 5
assert not list(dirs[-1].rglob("*.png")) and (dirs[-1] / "board.json").exists()
assert all(oct(x.stat().st_mode & 0o777) == "0o700" for x in (dirs[-1], dirs[-1].parent, dirs[-1].parent.parent)), "backups are owner-only (test-login.md)"
os.remove(root / "factory/board.json")
assert f("backup")[0] == 1                                                         # never overwrites with nothing
assert any("backups exist" in p for p in json.loads(f("doctor")[1])["problems"])   # doctor points at the backups
print("ok")
