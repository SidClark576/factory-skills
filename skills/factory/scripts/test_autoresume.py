#!/usr/bin/env python3
"""autoresume.py: reminds (never starts a session) about a stuck autopilot job only on a second sighting 10-40 min apart, once per stuck state, never in a repo a
claude session has open, never past 24h idle. Run: python3 test_autoresume.py"""
import json, tempfile, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import autoresume as A

tmp = Path(tempfile.mkdtemp(prefix="factory-autoresume-"))
repo = tmp / "repo"; repo.mkdir()
A.STATE = tmp / "state/state.json"; A.LOG = tmp / "state/log"
stamp = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
entry = {"job": "007-x", "updated": stamp, "act": "/factory resume 007-x", "takeover": True, "text": "007-x has no session"}
H = {"autopilot": True, "stuck": [entry]}
launched, dirs = [], set()
real_remind = A.remind
A.repos = lambda: [repo]
A.health = lambda r: H
A.open_dirs = lambda: dirs
A.remind = lambda r, e, dry: launched.append(e["text"]) or True


def run(ago=None):  # ago: minutes since the previous run
    if ago is not None and A.STATE.exists():
        import json
        st = json.loads(A.STATE.read_text()); st["ran"] = time.time() - ago * 60
        st["seen"] = {k: time.time() - ago * 60 for k in st["seen"]}; A.STATE.write_text(json.dumps(st))
    A.main(False)


run(); assert launched == []                                   # first sighting
run(ago=120); assert launched == []                            # previous run 2h ago (asleep): sighting resets
run(ago=15); assert len(launched) == 1 and "007-x" in launched[0], launched
run(ago=15); assert len(launched) == 1                         # same stuck state: reminded once
entry["updated"] = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
dirs.add(repo / "src")
run(); run(ago=15); assert len(launched) == 1                  # a claude session in the repo: skip
dirs.clear(); dirs.add(repo / ".claude/worktrees/w")
run(ago=15); assert len(launched) == 2                         # a worktree session is another checkout
entry["updated"] = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
run(); run(ago=15); assert len(launched) == 3                  # moved again and stuck again: a new state, a new reminder
entry["updated"] = (datetime.now(timezone.utc) - timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
run(); run(ago=15); assert len(launched) == 3                  # idle over 24h: the user's
entry.update(updated=stamp, act=None)
run(); run(ago=15); assert len(launched) == 3                  # no act (intake, report): the user's
H["autopilot"] = False; entry["act"] = "/factory resume 007-x"; entry["updated"] = "2026-11-04T00:00:00Z"
run(); run(ago=15); assert len(launched) == 3                  # autopilot off: nothing

# remind(): a notification and nothing else (no Terminal, no claude); a dry run sends nothing
calls = []
def fake_run(cmd, **kw):
    calls.append(cmd)
    return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
A.subprocess.run = fake_run
assert real_remind(repo, {"text": "007-x ä has no session"}, False) and len(calls) == 1 and calls[0][0] == "osascript" and "007-x" in calls[0][2], calls
assert not any(c[0] in ("open", "claude") for c in calls)
calls.clear(); assert real_remind(repo, {"text": "x"}, True) and calls == [], "dry run sends nothing"

# --emit <repo>: the Orca Automation precheck. Exit 0 and a .next file only when a resume is due; own clock per repo.
import json
st0 = tmp / "emit"; st0.mkdir(); A.STATE = st0 / "state.json"; A.LOG = st0 / "log"; launched.clear()
H["autopilot"] = True; entry.update(job="007-x", act="/factory resume 007-x", updated=stamp, takeover=True)
other = tmp / "other"; other.mkdir()
def emit(r=repo, ago=None):
    if ago is not None and A.STATE.exists():
        st = json.loads(A.STATE.read_text()); st["ran_repo"][str(r)] = time.time() - ago * 60
        st["seen"] = {k: time.time() - ago * 60 for k in st["seen"]}; A.STATE.write_text(json.dumps(st))
    return A.main(False, str(r))
assert emit() == 1 and not (st0 / "repo.next").exists()                  # first sighting: skip the run
assert emit(other) == 1                                                  # another repo's clock does not move this one
assert emit(ago=15) == 0 and "007-x" in (st0 / "repo.next").read_text()
assert emit(ago=15) == 1                                                 # same stuck state: reminded once
assert launched == [], "emit never reminds or opens anything"
H["autopilot"] = False; entry["updated"] = "2026-11-04T00:00:00Z"
assert emit() == 1 and emit(ago=15) == 1                                 # autopilot off: nothing

# --issues <repo>: the issue trigger's precheck
st1 = tmp / "issues"; st1.mkdir(); A.STATE = st1 / "state.json"
(repo / "factory").mkdir(exist_ok=True); (repo / "factory/project.md").write_text("Autopilot: yes\n")
fc = {"doctor": {"open_jobs": []}, "issues": {"issues": [{"number": 9}, {"number": 4}]}}
A._fctl = lambda r, *a: json.dumps(fc[a[0]])
dirs.clear()
assert A.issues_main(str(repo), False) == 1 and not (st1 / "repo.issue.next").exists()      # opt-in: no `Issue trigger: yes`
(repo / "factory/project.md").write_text("Autopilot: yes\nIssue trigger: yes\n")
dirs.add(repo.resolve()); assert A.issues_main(str(repo), False) == 1                                     # a session has the repo open
assert A.issues_main(str(repo), True, worktree=True) == 0; dirs.clear()                                   # --worktree: the job runs in its own worktree
fc["doctor"]["open_jobs"] = ["001-x:build"]; assert A.issues_main(str(repo), False) == 1       # one job per checkout
fc["doctor"]["open_jobs"] = []
assert A.issues_main(str(repo), True) == 0 and not (st1 / "repo.issue.next").exists()          # dry run writes nothing
assert A.issues_main(str(repo), False) == 0 and (st1 / "repo.issue.next").read_text() == "/factory run 4\n"   # lowest number first
assert A.issues_main(str(repo), False) == 0 and (st1 / "repo.issue.next").read_text() == "/factory run 4\n"   # try 2 of #4
assert A.issues_main(str(repo), False) == 0 and (st1 / "repo.issue.next").read_text() == "/factory run 9\n"   # #4 tried twice: next issue
fc["issues"]["issues"] = [{"number": 11}]
assert A.issues_main(str(repo), False) == 1                                                    # 3 starts in 24h: the cap
st = json.loads(A.STATE.read_text()); st["issue_tries"] = {k: [t - 90000 for t in v] for k, v in st["issue_tries"].items()}; A.STATE.write_text(json.dumps(st))
assert A.issues_main(str(repo), False) == 0                                                    # a day later it may start again
A._fctl = lambda r, *a: "error: gh not signed in"
st["issue_tries"] = {}; A.STATE.write_text(json.dumps(st)); assert A.issues_main(str(repo), False) == 1   # gh failure: skip, never guess
print("ok")
