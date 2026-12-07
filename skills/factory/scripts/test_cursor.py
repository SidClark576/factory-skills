#!/usr/bin/env python3
"""project.md `Cursor:` adds a Cursor hint to spawn entries for the bb workflow only; `model` stays a Claude name, so the chat
loop (plain Claude Code, no bb) is unchanged. `Second opinion:` adds one review from another model family on the first full review round: review-done records it
in `second_opinion` (never as a reviewer verdict), and a SERIOUS finding asks for a fix round.
Run: python3 test_cursor.py"""
import importlib.util, json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
spec = importlib.util.spec_from_file_location("fctl", F)
fctl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fctl)
CLAUDE = ("sonnet", "opus", "haiku")


def setup(cursor_line, size="S", second=None):
    root = Path(tempfile.mkdtemp(prefix="factory-cursor-"))
    jd = root / "factory/jobs/001-x"
    rd = jd / "rounds/1"
    rd.mkdir(parents=True)
    (root / "factory/project.md").write_text("Slopcheck: no\n" + (cursor_line + "\n" if cursor_line else ""))
    (jd / "spec.v1.md").write_text(f"## Size\n{size}\n")
    (rd / "diff.patch").write_text("diff --git a/src/a.ts b/src/a.ts\n")
    (rd / "delta.patch").write_text("diff --git a/src/a.ts b/src/a.ts\n")
    (rd / "code.md").write_text("VERDICT: PASS\nFalse alarms: 0\n")
    (rd / "build.md").write_text("## Changes\nsrc/a.ts\n")
    if second:
        (rd / "second.md").write_text(second)
    job = {"id": "001-x", "stage": "review", "ui": False, "start_tree": "T0", "reviewed_tree": "T0", "checkpoint": True,
           "rounds": [{"n": 1, "kind": "factory", "tree": "T1", "reviews": {"code": "pending"}}]}
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
    return root, job


def entry(root, job, role):
    cwd = os.getcwd()
    os.chdir(root)
    try:
        return fctl._agent_entry(job, role)
    finally:
        os.chdir(cwd)


# no Cursor line: no hint anywhere
root, job = setup("")
for role in ("builder", "code", "security", "approver"):
    e = entry(root, job, role)
    assert "cursor" not in e and "second" not in e, e

# opted in, S job: Cursor builds, model is still a Claude name for the chat loop
root, job = setup("Cursor:            builder S M   (inside bb only)\nSecond opinion:    codex, cursor")
b = entry(root, job, "builder")
assert b["cursor"] == "grok-4.6" and b["model"] in CLAUDE, b
c = entry(root, job, "code")
assert "cursor" not in c and c["model"] in CLAUDE, c
# Cursor built it, so only Codex gives the second opinion (never the builder's model on its own work)
assert [x["provider"] for x in c["second"]["chain"]] == ["codex"], c
assert c["second"]["out"].endswith("rounds/1/second.md") and c["second"]["patch"].endswith("rounds/1/diff.patch"), c
for role in ("security", "database", "uiux", "approver", "spec-writer"):
    e = entry(root, job, role)
    assert "cursor" not in e and "second" not in e, (role, e)

# M builds on Cursor too; L stays Claude, so Cursor may review it
root, job = setup("Cursor: builder S M\nSecond opinion: codex, cursor", size="M")
assert entry(root, job, "builder")["cursor"] == "grok-4.6"
root, job = setup("Cursor: builder S M\nSecond opinion: codex, cursor", size="L")
assert "cursor" not in entry(root, job, "builder")
assert [x["provider"] for x in entry(root, job, "code")["second"]["chain"]] == ["codex", "acp-cursor"]

# no Second opinion line: no second reviewer
root, job = setup("Cursor: builder S")
assert "second" not in entry(root, job, "code")

# once per job: not on a later round after a full review, not when second.md already exists
root, job = setup("Second opinion: codex")
job["rounds"] = [{"n": 1, "kind": "factory", "tree": "T1", "reviews": {"code": "CHANGES"}},
                 {"n": 2, "kind": "factory", "tree": "T2", "reviews": {"code": "pending"}}]
(root / "factory/jobs/001-x/rounds/2").mkdir()
assert "second" not in entry(root, job, "code")
root, job = setup("Second opinion: codex")
(root / "factory/jobs/001-x/rounds/1/second.md").write_text("Status: ok\nNo issues\n")
assert "second" not in entry(root, job, "code")

# fast lane (autopilot, only allowlisted paths): no second opinion
root, job = setup("Autopilot: yes\nSecond opinion: codex")
rd = root / "factory/jobs/001-x/rounds/1"
for p in ("diff.patch", "delta.patch"):
    (rd / p).write_text("diff --git a/README.md b/README.md\n")
cwd = os.getcwd(); os.chdir(root)
try:
    assert fctl._fast_paths(rd), "README.md should be on the fast-lane allowlist"
finally:
    os.chdir(cwd)
assert "second" not in entry(root, job, "code")


def review_done(root):
    p = subprocess.run([sys.executable, F, "review-done", "001-x"], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout), json.loads((root / "factory/board.json").read_text())["jobs"][0]


def nxt(root):
    p = subprocess.run([sys.executable, F, "next", "001-x"], cwd=root, capture_output=True, text=True)
    return json.loads(p.stdout)


SO = "Provider: codex gpt-5.6-terra\nThread: thr_x\nStatus: ok\n"
# SERIOUS: recorded, and with the Claude reviews passing it still asks for a fix round
root, job = setup("Second opinion: codex", second=SO + "SERIOUS src/a.ts:3 — drops the tenant check\nMINOR src/a.ts:9 — name\n")
out, j = review_done(root)
assert out["verdicts"]["code"][0] == "PASS" and j["rounds"][0]["reviews"] == {"code": "PASS"}, out   # never a reviewer verdict
assert j["second_opinion"] == {"provider": "codex", "model": "gpt-5.6-terra", "thread_id": "thr_x", "status": "ok",
                               "serious": 1, "minor": 1, "round": 1}, j
x = nxt(root); assert x.get("cmd") == "round-new 001-x factory" and "second-opinion" in x["what"], x
# MINOR only: recorded, no fix round
root, job = setup("Second opinion: codex", second=SO + "MINOR src/a.ts:9 — name\n")
out, j = review_done(root)
assert j["second_opinion"]["serious"] == 0 and "second-opinion" not in nxt(root).get("what", ""), j
# no provider could run: the report says why, the job goes on
root, job = setup("Second opinion: codex", second="Status: failed codex: usage limit\n")
out, j = review_done(root)
assert j["second_opinion"]["status"] == "failed codex: usage limit" and j["second_opinion"]["serious"] == 0, j

print("ok")
