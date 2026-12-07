#!/usr/bin/env python3
"""`F adopt`: a linked worktree made by another tool (Orca's "+") becomes a factory checkout: shared factory/, .env links, own lock.
Run: python3 test_adopt.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-adopt-")).resolve()
main, wtp = root / "main", root / "orca-wt"
env = {**os.environ, "HOME": str(root / "home")}


def sh(*a, cwd=main):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True, check=True).stdout


def f(*a, cwd):
    p = subprocess.run([sys.executable, F, *a], cwd=cwd, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout.strip()


main.mkdir(); sh("git", "init", "-q", "-b", "development"); sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
(main / ".gitignore").write_text("/factory/\n.env\n"); (main / "a.txt").write_text("x\n")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
(main / "factory/jobs").mkdir(parents=True); (main / "factory/project.md").write_text("Base branch: development\n")
(main / "factory/board.json").write_text('{"jobs": []}'); (main / ".env").write_text("SECRET=1\n")
sh("git", "worktree", "add", "-q", "-b", "orca/fix-x", str(wtp))                      # what Orca's "+" does

assert not (wtp / "factory").exists()
assert f("adopt", cwd=main)[0] == 2                                                     # the main checkout never adopts
rc, out = f("adopt", cwd=wtp); d = json.loads(out)
assert rc == 0 and d["ok"] and ".env" in d["linked"], out
assert (wtp / "factory").is_symlink() and (wtp / "factory").resolve() == (main / "factory").resolve()
assert (wtp / ".env").is_symlink() and not (wtp / "node_modules").exists()               # linked, never copied
assert json.loads(f("adopt", cwd=wtp)[1]) == {"ok": True, "already": True}               # idempotent
assert sh("git", "status", "--porcelain", cwd=wtp).strip() == "", "the link must not show up in git status"
# a job can start there: the lock is the worktree's own, so the main checkout's stays free
rc, out = f("lock", "acquire", "--session", "s1", "--job", "none", cwd=wtp)
assert rc == 0 and (main / "factory/.lock.orca-wt").exists() and not (main / "factory/.lock").exists(), (rc, out)
# a real factory/ folder is never overwritten
w2 = root / "other-wt"; sh("git", "worktree", "add", "-q", "-b", "orca/y", str(w2)); (w2 / "factory").mkdir()
rc, out = f("adopt", cwd=w2); assert rc == 2 and "own factory" in out, (rc, out)
print("test_adopt ok")
