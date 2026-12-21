#!/usr/bin/env python3
"""`F next --auto` stamps a job's stage when it hands out that stage's first step; a later `then` set adds no second entry;
plain `F next` stays read-only. Run: python3 test_stage_start.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-stage-start-"))
jd = root / "factory/jobs/001-x"
(jd / "rounds/1").mkdir(parents=True)
(root / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\n")
(jd / "feature.md").write_text("f"); (jd / "baseline.md").write_text("")
T0 = "2026-01-01T00:00:00Z"
ROUND = {"n": 1, "kind": "factory", "tree": None, "slopcheck": None, "reviews": {"security": "pending", "code": "pending"}}


def save(job):
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))


def board():
    return json.loads((root / "factory/board.json").read_text())["jobs"][0]


def f(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout.strip()


def stages():
    return [e["stage"] for e in board().get("stage_log") or []]


def hands_out(job, do, stage, board_stage=None, log=None):
    """--auto hands out `do`; the board and stage_log carry `stage` at once; the orchestrator's `then` set adds nothing."""
    save(job)
    before = [e["stage"] for e in job.get("stage_log") or []]
    assert json.loads(f("next", "001-x"))["do"] == do and board() == job, "plain next must not write the board"
    out = json.loads(f("next", "001-x", "--auto"))
    assert out["do"] == do, out
    want = log if log is not None else before + [stage]
    assert stages() == want and board()["stage"] == (board_stage or stage), (stage, board()["stage"], stages(), out)
    f("board", "001-x", "set", f'stage="{stage}"')
    assert stages() == want and board()["stage"] == stage, (stage, stages())
    return out


base = {"id": "001-x", "start_tree": "T0", "rounds": [], "reason": "", "started": T0}
# intake -> spec: the spec-writer is handed out
hands_out({**base, "stage": "intake", "stage_log": [{"stage": "intake", "at": T0}]}, "spawn", "spec")
# a second hand-out of the same step adds nothing
r = json.loads(f("next", "001-x", "--auto"))
assert r["do"] == "spawn" and r["agents"][0]["role"] == "spec-writer" and stages() == ["intake", "spec"], (r, stages())
# fast lane (autopilot): the spec step is stamped, and comes back unchanged until spec.v1.md exists
(root / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\nAutopilot: yes\n"); (jd / "feature.md").write_text("f\nLane: fast\n")
r = hands_out({**base, "stage": "intake", "stage_log": [{"stage": "intake", "at": T0}]}, "run", "spec")
assert "fast lane" in r["what"] and "fast lane" in json.loads(f("next", "001-x", "--auto"))["what"], r
(root / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\n"); (jd / "feature.md").write_text("f")
# build: round-new stamped it already; the builder hand-out is a repeat
log = [{"stage": s, "at": T0} for s in ("intake", "spec", "build")]
hands_out({**base, "stage": "build", "rounds": [dict(ROUND)], "stage_log": log}, "spawn", "build", log=["intake", "spec", "build"])
# build -> review: the reviewers are handed out (gate already passed)
(jd / "rounds/1/build.md").write_text("b")
(jd / "rounds/1/diff.patch").write_text("diff --git a/src/api/a.ts b/src/api/a.ts\n"); (jd / "rounds/1/delta.patch").write_text("diff --git a/src/api/a.ts b/src/api/a.ts\n")
(jd / "rounds/1/gate.md").write_text("GATE: PASS\n"); (jd / "rounds/1/slow-checks.md").write_text("SLOW: PASS\n")
r = hands_out({**base, "stage": "build", "rounds": [{**ROUND, "tree": "T1"}], "stage_log": log}, "spawn", "review")
assert [a["role"] for a in r["agents"]] == ["security", "code"], r
# review -> approve: the approver is handed out
log.append({"stage": "review", "at": T0})
done = {**ROUND, "tree": "T1", "reviews": {"security": "PASS", "code": "PASS"}}
hands_out({**base, "stage": "review", "rounds": [done], "stage_log": log}, "spawn", "approve")
# approve -> report: stage_log only, the board stage stays `approve` until the report is written
log.append({"stage": "approve", "at": T0})
(jd / "decision.md").write_text("APPROVE\n")
hands_out({**base, "stage": "approve", "rounds": [done], "stage_log": log}, "report", "report", board_stage="approve")
reported = board()
# an old job with no stage_log still answers, and starts a log
(jd / "decision.md").unlink()
hands_out({**base, "stage": "review", "rounds": [done]}, "spawn", "approve")
# fast lane (autopilot): the decision step is stamped `approve`, and comes back unchanged until decision.md exists
(root / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\nAutopilot: yes\n")
(jd / "rounds/1/diff.patch").write_text("diff --git a/src/components/Badge.tsx b/src/components/Badge.tsx\n")
r = hands_out({**base, "stage": "review", "rounds": [done], "stage_log": log[:4]}, "run", "approve")
assert "no approver" in r["what"] and "no approver" in json.loads(f("next", "001-x", "--auto")).get("what", ""), r
(root / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\n")
# a gate step is stamped `review` before the gate runs (next_action with stamp, no command run)
sys.path.insert(0, str(Path(F).parent))
import contextlib, io, os, fctl
(jd / "rounds/1/gate.md").unlink()
save({**base, "stage": "build", "rounds": [{**ROUND, "tree": "T1"}], "stage_log": log[:3]})
os.chdir(root)
with contextlib.redirect_stdout(io.StringIO()) as buf:
    fctl.next_action("001-x", stamp=True)
assert json.loads(buf.getvalue())["cmd"] == "gate 001-x" and stages() == ["intake", "spec", "build", "review"], (buf.getvalue(), stages())
# minutes: the total ends at the report hand-out while the board stage is still `approve`; the time before it is approve's
save({**reported, "stage": "approve"})
total, per = fctl._minutes(board())
want = round((fctl.parse(reported["stage_log"][-1]["at"]) - fctl.parse(T0)).total_seconds() / 60)
assert want > 0 and total == want and per["approve"] == want and per["report"] < 5, (total, want, per)
print("ok: stage start stamps")
