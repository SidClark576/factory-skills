#!/usr/bin/env python3
"""fctl refuses to run inside an agent-view worktree (.claude/worktrees/<name>), where factory/ is missing and the session
commits on its own; the repo itself still works. Run: python3 test_worktree.py"""
import subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
tmp = tempfile.TemporaryDirectory(prefix="factory-wt-")
root = Path(tmp.name)
wt = root / ".claude/worktrees/bg-1"
for d in (root, wt):
    d.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=d, check=True)
r = subprocess.run([sys.executable, F, "doctor"], cwd=wt, capture_output=True, text=True)
assert r.returncode == 2 and "refuses to run in a .claude/worktrees/" in r.stderr, (r.returncode, r.stderr)
r = subprocess.run([sys.executable, F, "doctor"], cwd=root / ".claude", capture_output=True, text=True)  # .claude/ in a normal repo
assert "refuses" not in r.stderr, r.stderr
r = subprocess.run([sys.executable, F, "doctor"], cwd=root, capture_output=True, text=True)
assert "refuses" not in r.stderr, r.stderr
tmp.cleanup()
print("ok")
