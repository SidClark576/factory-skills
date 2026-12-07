#!/usr/bin/env python3
"""`F next --auto`: runs the cmd steps itself, stops at a spawn, stops at once on a FAIL, inlines a stage file once per lock session."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-auto-")).resolve()
ENV = {**os.environ, "HOME": str(root / "home")}


def sh(*a):
    return subprocess.run(a, cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def f(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True, env=ENV)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout.strip()


def board():
    return json.loads((root / "factory/board.json").read_text())["jobs"][0]


def save(job):
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))


def lock(session):
    (root / "factory/.lock").write_text(json.dumps({"session": session, "job": "001-x", "since": "x", "heartbeat": "x"}))


sh("git", "init", "-q", "-b", "feat/x")
sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
(root / ".gitignore").write_text("/factory/\n"); (root / "src").mkdir(); (root / "src/a.ts").write_text("a\n")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
jd = root / "factory/jobs/001-x"; jd.mkdir(parents=True)
(root / "factory/lint.sh").write_text("exit 0\n")
(root / "factory/project.md").write_text("Has UI: yes; src/**\nSlopcheck: no\nCheck command: lint: sh factory/lint.sh\n")
(jd / "baseline.md").write_text("- lint: pass\n"); (jd / "feature.md").write_text("f\n")
(jd / "spec.v1.md").write_text("## Acceptance criteria\nAC1\n## UI\nyes\n## Size\nM\n")
(jd / "preflight.md").write_text("AC1: ready\n")
t0 = f("snapshot")
save({"id": "001-x", "branch": "feat/x", "stage": "spec", "ui": False, "start_tree": t0, "reviewed_tree": t0,
      "dev_server": {"port": 5180}, "rounds": []})
lock("s1")

r = json.loads(f("next", "001-x", "--auto"))
assert r["do"] == "spawn" and r["agents"][0]["role"] == "builder", r
assert r["ran"] == ["board 001-x set ui=true", "round-new 001-x factory"], r["ran"]
assert board()["ui"] is True and board()["round"] == 1
assert r["read"].endswith("stages/build.md") and r["read_text"].startswith("# 2 BUILD"), r.get("read_text", "")[:40]
r = json.loads(f("next", "001-x", "--auto"))
assert r["do"] == "spawn" and r["ran"] == [] and "read_text" not in r, r
lock("s2")
assert "read_text" in json.loads(f("next", "001-x", "--auto"))
assert "read_text" not in json.loads(f("next", "001-x", "--auto", "--no-read"))

(root / "src/a.ts").write_text("b\n")
(jd / "rounds/1").mkdir(parents=True, exist_ok=True)
(jd / "rounds/1/build.md").write_text("## Changes\n- src/a.ts\nChecks: lint pass\n")
(root / "factory/lint.sh").write_text("exit 1\n")
r = json.loads(f("next", "001-x", "--auto"))
assert r["do"] == "stopped" and r["why"] == "FAIL" and r["cmd"] == "gate 001-x" and r["ran"] == ["build-done 001-x"], r
assert '"gate": "FAIL"' in r["output"] and len(board()["rounds"]) == 1

(root / "factory/lint.sh").write_text("exit 0\n"); (jd / "rounds/1/gate.md").unlink()
r = json.loads(f("next", "001-x", "--auto"))
assert r["do"] == "run" and "cmd" not in r and r["ran"] == ["gate 001-x"] and "checkpoint" in r["why"], r
j = board(); j["checkpoint"] = True; save(j)
r = json.loads(f("next", "001-x", "--auto"))
assert r["do"] == "spawn" and r["ran"] == ["slow 001-x"], r
print("ok")
