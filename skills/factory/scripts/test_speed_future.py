#!/usr/bin/env python3
"""Lean launch: `F adopt` (via _link_worktree) and `scripts/fjob` seed .claude/settings.local.json from launch/settings.json
in the new worktree before Claude starts; never over an existing one, never in the main checkout.
Run: python3 test_speed_future.py"""
import json, os, stat, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
F, FJOB, LAUNCH = str(HERE / "fctl.py"), str(HERE / "fjob"), (HERE.parent / "launch/settings.json").read_text()
root = Path(tempfile.mkdtemp(prefix="factory-speed-")).resolve()
env = {**os.environ, "HOME": str(root / "home"), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}  # HOME: no global gitignore covers settings.local.json


def sh(*a, cwd, check=True):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True, env=env, check=check)


def repo(name):
    m = root / name
    m.mkdir()
    sh("git", "init", "-q", "-b", "development", cwd=m)
    (m / ".gitignore").write_text("/factory/\n")
    (m / "a.txt").write_text("x\n")
    sh("git", "add", "-A", cwd=m); sh("git", "commit", "-qm", "base", cwd=m)
    (m / "factory/jobs").mkdir(parents=True)
    (m / "factory/project.md").write_text("Base branch: development\n")
    (m / "factory/board.json").write_text('{"jobs": []}')
    return m


main = repo("main")

# --- _link_worktree (through F adopt): seeds, ignores, never touches main
w1 = root / "w1"
sh("git", "worktree", "add", "-q", "-b", "w1", str(w1), cwd=main)
r = sh(sys.executable, F, "adopt", cwd=w1, check=False)
out = json.loads(r.stdout)
assert r.returncode == 0 and out["ok"], r.stdout + r.stderr
cfg = w1 / ".claude/settings.local.json"
assert cfg.is_file() and not cfg.is_symlink() and cfg.read_text() == LAUNCH, "launch/settings.json copied into the worktree"
assert any("lean launch" in n for n in out["notes"]), out
assert not (main / ".claude").exists(), "never writes into the main checkout"
assert sh("git", "status", "--porcelain", cwd=w1).stdout.strip() == "", "the seeded file must not show up in git status"

# an existing settings.local.json is never overwritten
w2 = root / "w2"
sh("git", "worktree", "add", "-q", "-b", "w2", str(w2), cwd=main)
(w2 / ".claude").mkdir()
(w2 / ".claude/settings.local.json").write_text('{"mine": true}')
r = sh(sys.executable, F, "adopt", cwd=w2, check=False)
assert r.returncode == 0, r.stdout + r.stderr
assert (w2 / ".claude/settings.local.json").read_text() == '{"mine": true}'
assert not any("lean launch" in n for n in json.loads(r.stdout)["notes"])

# --- fjob with a fake orca on PATH: the file exists before `agent launch`; a failed create stops cleanly
main = repo("main2")  # its own .git/info/exclude: fjob must ignore the file itself
bin_ = root / "bin"
bin_.mkdir()
log, wt3 = root / "orca.log", root / "w3"
sh("git", "worktree", "add", "-q", "-b", "w3", str(wt3), cwd=main)
(bin_ / "orca").write_text(f"""#!/bin/bash
echo "$* | settings=$([ -f '{wt3}/.claude/settings.local.json' ] && echo yes || echo no)" >> '{log}'
if [ "$1 $2" = "worktree create" ]; then
  [ -n "${{FAKE_FAIL:-}}" ] && {{ echo '{{"ok":false}}'; exit 7; }}
  [ -n "${{FAKE_NOID:-}}" ] && {{ echo '{{"ok":true,"result":{{"path":"{wt3}"}}}}'; exit 0; }}
  echo '{{"id":"req1","ok":true,"result":{{"worktree":{{"id":"repo1::{wt3}","path":"{wt3}"}}}}}}'
fi
""")
(bin_ / "orca").chmod(0o755)
fenv = {**env, "PATH": f"{bin_}:{os.environ['PATH']}"}


def fjob(*a, **extra):
    log.write_text("")
    return subprocess.run([FJOB, *a], cwd=main, capture_output=True, text=True, env={**fenv, **extra})


r = fjob("Add a thing")
calls = log.read_text().splitlines()
assert r.returncode == 0, r.stdout + r.stderr
assert len(calls) == 2 and calls[0].startswith("worktree create ") and "--agent" not in calls[0], calls
assert "--base-branch origin/development" in calls[0] and "--name add-a-thing" in calls[0], calls[0]
assert calls[1].startswith(f"agent launch --agent claude --worktree id:repo1::{wt3} --prompt /factory Add a thing --focus --json"), calls[1]
assert calls[1].endswith("settings=yes"), "settings.local.json must exist before Claude starts"
assert (wt3 / ".claude/settings.local.json").read_text() == LAUNCH
assert sh("git", "status", "--porcelain", cwd=wt3).stdout.strip() == "", "fjob's seeded file is ignored too"

(wt3 / ".claude/settings.local.json").write_text('{"mine": 1}')  # never overwritten; no id → path selector
r = fjob("x", "slug-x", FAKE_NOID="1")
calls = log.read_text().splitlines()
assert r.returncode == 0 and f"--worktree path:{wt3} " in calls[1], calls
assert (wt3 / ".claude/settings.local.json").read_text() == '{"mine": 1}'

r = fjob("x", FAKE_FAIL="1")
calls = log.read_text().splitlines()
assert r.returncode == 7 and "worktree create failed" in r.stderr, (r.returncode, r.stderr)
assert len(calls) == 1, "no agent launch after a failed create"
print("test_speed_future ok")
