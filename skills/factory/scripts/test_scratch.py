#!/usr/bin/env python3
"""`scratch`: a throwaway worktree with the checkout's current changes, where the code reviewer breaks code on purpose.
Run: python3 test_scratch.py"""
import os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).parent / "fctl.py")
r = Path(tempfile.mkdtemp(prefix="factory-scratch-"))
g = lambda *a, cwd=r: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout
g("init", "-q"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
(r / ".gitignore").write_text(".env.local\nnode_modules/\n/factory/\n")
(r / "a.ts").write_text("export const a = 1\n")
g("add", "-A"); g("commit", "-qm", "init")
(r / "a.ts").write_text("export const a = 2\n")            # tracked change
(r / "b.ts").write_text("export const b = 1\n")            # untracked new file
(r / ".env.local").write_text("SECRET=x\n")                # ignored credentials: never copied
(r / "node_modules/pkg").mkdir(parents=True); (r / "node_modules/.bin").mkdir(); (r / "node_modules/.vite-temp").mkdir()
(r / "factory/jobs").mkdir(parents=True)
marker = Path(tempfile.mkdtemp(prefix="factory-scratch-hook-")) / "HOOK_RAN"  # absolute: inside a worktree $GIT_DIR is .git/worktrees/<name>
hook = r / ".git/hooks/post-checkout"
hook.write_text(f"#!/bin/sh\ntouch '{marker}'\n"); hook.chmod(0o755)
g("config", "core.hooksPath", str(r / ".git/hooks"))      # a global core.hooksPath (this machine has one) would hide the repo hook
before = g("status", "--porcelain")


def run(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=r, capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


code, out = run("scratch", "001-x-code")
s = Path(out)
assert code == 0 and s.is_dir() and s != r, out
assert (s / "a.ts").read_text() == "export const a = 2\n" and (s / "b.ts").exists(), "changes not carried"
assert not (s / ".env.local").exists(), "credentials copied"
assert not (s / "factory").exists() and not marker.exists(), "factory/ copied or a checkout hook ran"
assert (s / "node_modules").is_dir() and not (s / "node_modules").is_symlink() and (s / "node_modules/pkg").is_symlink() and (s / "node_modules/.bin").is_symlink()
assert not (s / "node_modules/.vite-temp").exists(), "a cache folder linked back into the checkout"
(s / "node_modules/.vite").mkdir()                          # a test runner's cache lands in the scratch copy, not the checkout
assert not (r / "node_modules/.vite").exists()
(s / "a.ts").write_text("broken\n")                         # breaking code in scratch leaves the checkout alone
assert (r / "a.ts").read_text() == "export const a = 2\n" and g("status", "--porcelain") == before

assert run("scratch", "001-x-code")[0] == 0 and (s / "a.ts").read_text() == "export const a = 2\n"   # a rerun starts clean
assert run("scratch", "001-x-code", "--drop") == (0, "") and not s.exists()
assert g("worktree", "list").count("\n") == 1, g("worktree", "list")
assert run("scratch", "../evil")[0] == 2                    # a name is a name, not a path

bad = r / "unreadable.ts"; bad.write_text("x"); bad.chmod(0)  # a step failing after `worktree add` leaves nothing registered
assert run("scratch", "001-x-code")[0] == 2 and not s.exists() and g("worktree", "list").count("\n") == 1, g("worktree", "list")
bad.chmod(0o644)
print("ok")
