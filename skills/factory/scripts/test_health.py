#!/usr/bin/env python3
"""`health`: unfinished jobs nobody is moving, each with its next step (a job sat at build for two days unnoticed).
Run: python3 test_health.py"""
import json, os, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
F = str(HERE / "fctl.py")


def iso(**ago):
    return (datetime.now(timezone.utc) - timedelta(**ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def job(i, stage, **ago):
    return {"id": i, "stage": stage, "updated": iso(**ago)}


r = Path(tempfile.mkdtemp(prefix="factory-health-"))
subprocess.run(["git", "init", "-q"], cwd=r, check=True)
(r / "factory").mkdir()


def run(*a, cwd=r):
    p = subprocess.run([sys.executable, F, *a], cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def board(jobs, lock=None):
    (r / "factory/board.json").write_text(json.dumps({"jobs": jobs}))
    (r / "factory/.lock").unlink(missing_ok=True)
    if lock:
        (r / "factory/.lock").write_text(json.dumps(lock))


# nothing stuck: finished jobs, and an active job updated recently
board([job("001-a", "shipped", days=3), job("002-b", "cancelled", days=3), job("003-c", "build", minutes=30)])
assert run("health") == (0, "nothing is stuck"), run("health")
assert run("health", "--quiet") == (0, ""), run("health", "--quiet")

# idle agent stage with no live session: stuck, with its next step
board([job("005-items", "build", days=2)])
code, out = run("health")
assert code == 1 and "005-items" in out and "build" in out and "2d" in out and "/factory resume 005-items" in out and "/factory cancel 005-items" in out, out
assert run("health", "--quiet") == (1, "factory: 1 job needs attention, run F health"), run("health", "--quiet")

# a live lock on that job (fresh heartbeat) means a session is on it: not stuck
board([job("005-items", "build", days=2)], {"session": "s", "job": "005-items", "heartbeat": iso(minutes=5)})
assert run("health")[0] == 0, run("health")

# sessions lock with the short id too ("014" for 014-12-csv-import, seen in a real repo): still the same job
board([job("014-12-csv-import", "build", days=2)], {"session": "s", "job": "014", "heartbeat": iso(minutes=5)})
assert run("health")[0] == 0, run("health")
board([job("0140-other", "build", days=2)], {"session": "s", "job": "014", "heartbeat": iso(minutes=5)})
assert run("health")[0] == 1, run("health")

# a live lock on ANOTHER job does not silence this one
board([job("005-items", "build", days=2)], {"session": "s", "job": "006-other", "heartbeat": iso(minutes=5)})
assert run("health")[0] == 1, run("health")

# a lock without a heartbeat, a garbled stamp, a job with no stamp at all: reported, never a crash
board([{"id": "007-bad", "stage": "build", "updated": "garbage"}, {"id": "008-none", "stage": "spec"}],
      {"session": "s", "job": "007-bad"})
code, out = run("health")
assert code == 1 and "007-bad" in out and "008-none" in out and "unreadable" in out, out
assert json.loads(run("doctor")[1])["stuck"], run("doctor")

# a stale lock still counts as stuck, and says a takeover needs the user
board([job("005-items", "build", hours=5)], {"session": "s", "job": "005-items", "heartbeat": iso(hours=5)})
code, out = run("health")
assert code == 1 and "5h" in out and "lock" in out, out

# waiting on the user: report and needs-human name their own commands
board([job("010-r", "report", hours=3), job("011-n", "needs-human", hours=26)])
code, out = run("health")
assert code == 1 and "/factory ship 010-r" in out and "/factory approve 011-n" in out and "26h" in out, out

# doctor carries the same lines
board([job("005-items", "build", days=2)])
d = json.loads(run("doctor")[1])
assert len(d["stuck"]) == 1 and "005-items" in d["stuck"][0], d

# not a factory repo (no board): --quiet stays silent, so the SessionStart hook prints nothing
other = Path(tempfile.mkdtemp(prefix="factory-health-none-"))
assert run("health", "--quiet", cwd=other) == (0, ""), run("health", "--quiet", cwd=other)
print("ok")
