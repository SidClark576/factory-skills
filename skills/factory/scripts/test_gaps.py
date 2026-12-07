#!/usr/bin/env python3
"""Regression tests for the gaps found in the second audit (lock, atomic board, parsing, odd paths, backup safety, py3.9).
Run: python3 test_gaps.py"""
import json, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
F = str(HERE / "fctl.py")
sys.path.insert(0, str(HERE))
import fctl  # noqa: E402

HOME = Path(tempfile.mkdtemp(prefix="factory-gaps-home-"))
(HOME / ".claude").mkdir()
for d in ("skills", "agents"):  # stamp() reads the real skill files; backups must land in the throwaway HOME
    os.symlink(Path.home() / ".claude" / d, HOME / ".claude" / d)


def mk(git=True):
    r = Path(tempfile.mkdtemp(prefix="factory-gaps-"))
    (r / "factory/jobs").mkdir(parents=True)
    (r / "factory/project.md").write_text("Base branch: development\nHas UI: no\nSlopcheck: no\nEscalate paths: *.sql, supabase/**\n")
    if git:
        for c in (["init", "-q", "-b", "feat/x"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
            subprocess.run(["git", *c], cwd=r, check=True, capture_output=True)
    return r


def run(r, *a, py=sys.executable):
    p = subprocess.run([py, F, *a], cwd=r, capture_output=True, text=True, env={**os.environ, "HOME": str(HOME)})
    return p.returncode, p.stdout.strip()


def board(r, jobs):
    (r / "factory/board.json").write_text(json.dumps({"jobs": jobs}))


# ---- python 3.9 compatibility (the system python on macOS)
if Path("/usr/bin/python3").exists():
    p = subprocess.run(["/usr/bin/python3", "-m", "py_compile", F], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr

# ---- lock: any other session's lock blocks, however old; --force takes over; non-owners learn they are not the owner
r = mk(False)
assert run(r, "lock", "acquire", "--session", "A", "--job", "001")[0] == 0
rc, out = run(r, "lock", "acquire", "--session", "B"); assert rc == 3 and "LOCKED" in out and "stale=False" in out, out
old = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
(r / "factory/.lock").write_text(json.dumps({"session": "A", "job": "001", "since": old, "heartbeat": old}))
rc, out = run(r, "lock", "acquire", "--session", "B"); assert rc == 3 and "stale=True" in out, out        # old locks are not taken silently
assert run(r, "lock", "touch", "--session", "B")[0] == 4 and run(r, "lock", "release", "--session", "B")[0] == 4
assert run(r, "lock", "acquire", "--session", "B", "--force")[0] == 0
assert run(r, "lock", "touch", "--session", "A")[0] == 4
assert run(r, "lock", "acquire")[0] == 2                                                                    # --session is required
(r / "factory/.lock").write_text("garbage")
assert run(r, "lock", "acquire", "--session", "C")[0] == 3                                                  # unreadable lock is not overwritten
(r / "factory/.lock").unlink()
assert run(r, "lock", "release", "--session", "C") == (0, "ok (no lock)")

# ---- atomic, serialised board writes
r = mk(False)
board(r, [{"id": "001-x", "stage": "build", "tokens": 0, "rounds": []}])
with ThreadPoolExecutor(12) as ex:
    list(ex.map(lambda _: run(r, "board", "001-x", "add", "tokens", "1"), range(12)))
assert json.loads((r / "factory/board.json").read_text())["jobs"][0]["tokens"] == 12                        # no lost updates
assert run(r, "board", "001-x", "set", "a=abc")[1].startswith("error:")                                    # no traceback on bad input
assert run(r, "board", "001-x", "set", "rounds.3.x=1")[1].startswith("error:")
assert run(r, "shiplog", "nope", "hi")[0] != 0

# ---- job-new refuses odd slugs and protected branches
r = mk()
board(r, [])
assert run(r, "job-new", "a b/c", "t", "feat/y")[0] == 2 and run(r, "job-new", "ok", "t", "development")[0] == 2 and run(r, "job-new", "ok", "t", "main")[0] == 2
assert run(r, "job-new", "ok", "t", "feat/y") == (0, "001-ok")

# ---- backup: never copies a broken board, never rotates good copies out, survives symlinks and stray files
r = mk(False)
board(r, [{"id": "001-x", "stage": "report", "rounds": []}])
assert run(r, "backup")[0] == 0
bdir = Path(run(r, "backup")[1]).parent
(bdir / ".DS_Store").write_text("x")                                                                          # stray file must not stop rotation
os.symlink("/nonexistent", r / "factory/dangling")
for _ in range(7):
    assert run(r, "backup")[0] == 0; time.sleep(1.05)
assert len([d for d in bdir.iterdir() if d.is_dir()]) == 5
(r / "factory/board.json").write_text("{not json")
assert run(r, "backup")[0] == 1
board(r, [])
assert run(r, "backup")[0] == 1                                                                              # empty board must not displace a populated backup

# ---- spec parsing
S = fctl._section
assert S("### Open questions\n- who?\n", "Open questions")
assert S("## Open questions\n**None**\n## x", "Open questions") == ""
assert S("## Open questions\nNone, but should we X?\n", "Open questions")
assert S("## UI\n**yes**\n", "UI").startswith("yes")
for txt, want in (("**S**", "S"), ("Size: S", "S"), ("Small - 2 files", "S"), ("medium", "M"), ("L", "L"), ("S | M | L", None), ("`M`", "M")):
    j = mk(False); (j / "factory/jobs/001-x").mkdir(parents=True); (j / "factory/jobs/001-x/spec.v1.md").write_text(f"## Size\n{txt}\n")
    old = os.getcwd(); os.chdir(j)
    try:
        assert fctl._size({"id": "001-x"}) == want, (txt, fctl._size({"id": "001-x"}))
    finally:
        os.chdir(old)

# ---- budget strings
for v, want in (("15,000,000", 15e6), ("1.5M", 1.5e6), ("0", 15e6), ("1.5.3M", 15e6), ("2e6", 15e6), ("15 000 000", 15e6), ("-1", 15e6), ("abc", 15e6), ("300k", 3e5)):
    j = mk(False); (j / "factory/project.md").write_text(f"Job budget: {v}\n")
    old = os.getcwd(); os.chdir(j)
    try:
        assert fctl._budget({"id": "none"}) == want, (v, fctl._budget({"id": "none"}))
    finally:
        os.chdir(old)

# ---- verdict first line variants
for first in ("VERDICT: PASS", "**VERDICT: PASS**", "Verdict: pass", "﻿VERDICT: PASS", "PASS"):
    f = r / "v.md"; f.write_text(first + "\nFalse alarms: 0\n")
    assert json.loads(run(r, "verdict", str(f))[1])["verdict"] == "PASS", first

# ---- odd paths: unicode names and diff.noprefix still reach the path lists, so the database reviewer and security lens see them
r = mk()
subprocess.run(["git", "config", "diff.noprefix", "true"], cwd=r)
(r / "supabase/migrations").mkdir(parents=True); (r / "README.md").write_text("x")
subprocess.run("git add -A && git commit -qm base", shell=True, cwd=r, check=True)
t0 = run(r, "snapshot")[1]
(r / "supabase/migrations/é.sql").write_text("select 1;"); (r / "README.md").write_text("y")
t1 = run(r, "snapshot")[1]
assert run(r, "patches", "factory/jobs/001-x", "1", t0, t0, t1)[0] == 0
paths = fctl._paths_of(r / "factory/jobs/001-x/rounds/1/delta.patch")
assert "supabase/migrations/é.sql" in paths and "README.md" in paths, paths
assert "diff --git a/README.md b/README.md" in (r / "factory/jobs/001-x/rounds/1/delta.patch").read_text()   # prefixes forced despite noprefix
# snapshot from a subfolder and in a repo with no commits
sub = r / "supabase"; assert run(sub, "snapshot")[1] == t1
n = mk(); (n / "a.txt").write_text("x"); rc, t = run(n, "snapshot"); assert rc == 0 and len(t) == 40, (rc, t)

# ---- next: states it must not guess about
r = mk()
(r / "factory/jobs/001-x/rounds/1").mkdir(parents=True)
job = {"id": "001-x", "stage": "canceled", "branch": "feat/x", "ui": False, "start_tree": "T0", "reviewed_tree": "T0",
       "rounds": [{"n": 1, "kind": "factory", "tree": "T1", "reviews": {"security": "pending", "code": "pending", "uiux": "n/a"}}]}
board(r, [job])
nx = lambda: json.loads(run(r, "next", "001-x")[1])
assert nx()["do"] == "ask" and "unknown stage" in nx()["why"]                                                # typo'd stage never starts a build
job["stage"] = "build"; (r / "factory/jobs/001-x/rounds/1/build.md").write_text("b"); board(r, [job])
g1 = r / "factory/jobs/001-x/rounds/1"; (g1 / "gate.md").write_text("GATE: PASS\n"); (g1 / "slow-checks.md").write_text("SLOW: PASS\n")
x = nx(); assert x["do"] == "run" and x["cmd"] == "patches factory/jobs/001-x 1 T0 T0 T1", x                  # missing patches are written first
(r / "factory/jobs/001-x/rounds/1/diff.patch").write_text(""); (r / "factory/jobs/001-x/rounds/1/delta.patch").write_text("")
(r / "factory/jobs/001-x/rounds/1/delta.paths").write_text("docs/a.md\0")
job["rounds"][0]["reviews"] = {"security": "pending", "code": "pending", "uiux": "n/a"}; board(r, [job])
x = nx(); assert x["do"] == "spawn" and [a["role"] for a in x["agents"]] == ["code"] and "autopasses security" in x["then"][0], x      # docs-only: no security review
job["rounds"][0]["reviews"] = {"security": "changes", "code": "PASS", "uiux": "n/a"}; board(r, [job])
x = nx(); assert x["do"] == "ask" and "review state" in x["why"], x                                            # "changes" is not CHANGES: ask, do not run on
job["rounds"][0]["reviews"] = {}; board(r, [job]); assert nx()["do"] == "ask"
job["rounds"][0]["reviews"] = {"security": "pending", "code": "pending", "uiux": "n/a"}; job["attempts"] = {"code-1": 2}; board(r, [job])
x = nx(); assert x["do"] == "escalate" and "no output twice" in x["reason"], x
job["attempts"] = {}; job["branch"] = "feat/other"; board(r, [job])
x = nx(); assert x["do"] == "ask" and "branch" in x["why"], x                                                 # branch switched mid-job

# ---- scope: option-looking refs refused; the job's own tooling edits are not flagged as tooling
assert run(r, "scope", "001-x", "--output=/tmp/xx", "HEAD")[0] == 2

# ---- globs
G = fctl._glob_re
assert G("*.sql").match("a/b/x.sql") and G("supabase/**").match("supabase/a/b.sql") and not G("src/*.ts").match("src/a/b.ts")
print("ok")
