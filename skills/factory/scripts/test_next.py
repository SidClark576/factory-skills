#!/usr/bin/env python3
"""Walks a throwaway job through every stage and checks what `fctl.py next` says. Run: python3 test_next.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-next-"))
(root / "factory/jobs/001-x/rounds/1").mkdir(parents=True)
jd = root / "factory/jobs/001-x"
(root / "factory/project.md").write_text("Has UI: yes; src/**\nSlopcheck: yes\nAuth for local checks: hosted\nTest login: none\n")
job = {"id": "001-x", "stage": "intake", "ui": True, "start_tree": None, "dev_server": {"port": 5180}, "rounds": [], "reason": ""}


def save():
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))


def nxt(role=None, patches=True):
    if patches:
        for r_ in job["rounds"]:
            d_ = jd / "rounds" / str(r_["n"]); d_.mkdir(parents=True, exist_ok=True)
            for nm in ("diff.patch", "delta.patch"):
                if not (d_ / nm).exists(): (d_ / nm).write_text("")
            if "pending" in (r_.get("reviews") or {}).values() and not (d_ / "gate.md").exists():
                (d_ / "gate.md").write_text("GATE: PASS\n"); (d_ / "slow-checks.md").write_text("SLOW: PASS\n")
    save()
    cmd = [sys.executable, F, "next" if role is None else "brief", "001-x"] + ([role] if role else [])
    p = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout) if role is None else p.stdout


def expect(res, do, **kw):
    assert res["do"] == do, (do, res)
    for k, v in kw.items():
        assert v in json.dumps(res), (k, v, res)


expect(nxt(), "ask", why="intake")
(jd / "feature.md").write_text("f")
expect(nxt(), "run", what="baseline")
job["start_tree"] = "T0"; (jd / "baseline.md").write_text("")
expect(nxt(), "spawn", agent="factory-spec-writer")
job["stage"] = "spec"
expect(nxt(), "spawn", agent="factory-spec-writer")
(jd / "spec.v1.md").write_text("s")
expect(nxt(), "run", what="preflight")
(jd / "preflight.md").write_text("AC1 browser: NOT READY (hosted auth)\n")
expect(nxt(), "ask", why="NOT READY")
(jd / "preflight.md").write_text("AC1 browser: ready\n")
expect(nxt(), "run", cmd="round-new")
# round 1
job["stage"] = "build"
job["rounds"] = [{"n": 1, "kind": "factory", "tree": None, "slopcheck": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]
expect(nxt(), "spawn", agent="factory-builder")
assert "dev: http://localhost:5180" in nxt("builder") and "login" not in nxt("builder")  # hosted auth: no login passed
(jd / "rounds/1/build.md").write_text("b")
expect(nxt(), "run", what="snapshot")
job["rounds"][0]["tree"] = "T1"
expect(nxt(), "run", why="checkpoint")
job["checkpoint"] = True
r = nxt()                                        # no delta.patch -> no UI -> uiux auto-passes, the others spawn
assert [a["role"] for a in r["agents"]] == ["security", "code"] and "autopasses uiux" in r["then"][0] and "review-done" in r["then"][0], r
job["rounds"][0]["reviews"]["security"] = job["rounds"][0]["reviews"]["code"] = "PASS"
expect(nxt(), "run", cmd="review-done")          # only uiux left and no UI -> review-done writes the pass
job["rounds"][0]["reviews"]["security"] = job["rounds"][0]["reviews"]["code"] = "pending"
(jd / "rounds/1/delta.patch").write_text("diff --git a/src/api/a.tsx b/src/api/a.tsx\n")  # api/ is security-relevant
r = nxt()
expect(r, "spawn")
assert [a["role"] for a in r["agents"]] == ["security", "code", "uiux"], r
assert "mode: browser" in nxt("uiux")
job["rounds"][0]["reviews"] = {"security": "PASS", "code": "CHANGES", "uiux": "PASS"}
expect(nxt(), "run", cmd="round-new")             # first fix round allowed
# round 2 and 3 both CHANGES -> cap
for n in (2, 3):
    job["rounds"].append({"n": n, "kind": "factory", "tree": f"T{n}", "slopcheck": None, "reviews": {"security": "PASS", "code": "CHANGES", "uiux": "n/a"}})
    (jd / f"rounds/{n}").mkdir(exist_ok=True)
    (jd / f"rounds/{n}/build.md").write_text("b")
expect(nxt(), "escalate", reason="2 fix rounds")
job["rounds"][-1]["reviews"] = {"security": "PASS", "code": "PASS", "uiux": "n/a"}
expect(nxt(), "run", what="slopcheck")
job["rounds"][-1]["slopgate"] = "WORSE"
expect(nxt(), "escalate", reason="slopcheck")
job["rounds"][-1]["slopgate"] = "OK"
expect(nxt(), "run", what="checks")
(jd / "rounds/3/checks.md").write_text("ok")
expect(nxt(), "spawn", agent="factory-approver")
job["stage"] = "approve"
expect(nxt(), "spawn", agent="factory-approver")
(jd / "decision.md").write_text("VERDICT: ESCALATE\n- Escalating on the migration path.\n")
expect(nxt(), "run", what="without an allowed")                     # paths alone: sent back to a fresh approver once
(jd / "decision.md").write_text("ESCALATE\n- Escalate because: migration\n")
expect(nxt(), "run", what="without an allowed")                     # a migration is not an allowed reason either
(jd / "decision.md").write_text("ESCALATE\n- **Escalate because:** not-verified (AC3 has no proof)\n")
expect(nxt(), "escalate", reason="did not APPROVE")
(jd / "decision.md").write_text("VERDICT: ESCALATE\n- Escalating on the migration path.\n")
(jd / "decision.resent.md").write_text("ESCALATE\n")                    # already sent back once this round
expect(nxt(), "escalate", reason="did not APPROVE")                 # second time: the user decides
(jd / "decision.md").write_text("APPROVE\n")
expect(nxt(), "report")
job["stage"] = "report"
job["handchecks_v"] = 2                                         # as job-new writes it
expect(nxt(), "report")
(jd / "report.md").write_text("r")
expect(nxt(), "run", cmd="handchecks")                         # Verified by Claude is written even when nothing needs the user
(jd / "handchecks.md").write_text("## Verified by Claude\n- AC1: tests pass\n")
expect(nxt(), "done")
job["stage"] = "shipped"
expect(nxt(), "done")
job["stage"] = "build"
job["rounds"].append({"n": 4, "kind": "quick", "tree": "T4", "slopcheck": None, "reviews": {"security": "skipped", "code": "skipped", "uiux": "skipped"}})
(jd / "rounds/4").mkdir(exist_ok=True)
(jd / "rounds/4/build.md").write_text("b")
expect(nxt(), "ask", why="quick round")
assert "reviews: factory/jobs/001-x/rounds/3" in nxt("builder")  # last FULL review, not the skipped quick round

# ---- cases found in review
import os, time
def run_f(*a):
    save(); p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True); assert p.returncode == 0, p.stdout + p.stderr
    global job; job = json.loads((root / "factory/board.json").read_text())["jobs"][0]; return p.stdout.strip()
for g in ("spec*.md", "preflight.md", "decision.md", "report*.md", "decision*.md"):
    for fn in jd.glob(g): fn.unlink()
job.update(stage="intake", rounds=[], start_tree="T0", dev_server=None, ui=False, tokens=0)
(jd / "feature.md").write_text("f")
(jd / "spec.v1.md").write_text("## Open questions\n- which provider?\n## UI\nno\n")
expect(nxt(), "ask", why="open questions")          # intake with a spec on disk behaves as the spec stage
os.utime(jd / "feature.md", (time.time() + 60, time.time() + 60))   # answers appended after the spec
expect(nxt(), "spawn", agent="factory-spec-writer")
(jd / "spec.v2.md").write_text("## Open questions\nNone\n## Options\n- A\n- B\n## UI\nyes\n")
os.utime(jd / "spec.v2.md", (time.time() + 120, time.time() + 120))
expect(nxt(), "ask", why="options")
(jd / "feature.md").write_text("f\n## Chosen option\nA\n"); os.utime(jd / "feature.md", (time.time() + 30, time.time() + 30))
expect(nxt(), "run", what="preflight")
(jd / "preflight.md").write_text("AC1 browser: not ready (hosted auth)\n")
expect(nxt(), "ask", why="NOT READY")               # lowercase must count
(jd / "preflight.md").write_text("AC1 human\n")
expect(nxt(), "run", cmd="set ui=true")             # UI derived from the spec's ## UI section
job["ui"] = True
expect(nxt(), "run", cmd="round-new")
job["stage"] = "build"
expect(nxt(), "run", cmd="round-new")               # build stage with no rounds yet must not crash
for i in (1, 2, 3, 4):
    (jd / f"rounds/{i}/build.md").unlink(missing_ok=True)
job["rounds"] = [{"n": 1}]                          # an old-style entry without kind/reviews
expect(nxt(), "run", what="dev server")
job["dev_server"] = {"port": 5180}
expect(nxt(), "spawn", agent="factory-builder")
job["rounds"] = [{"n": 1, "kind": "factory", "tree": "T"}, {"n": 2, "kind": "factory", "tree": None, "reviews": {}}]
expect(nxt(), "run", cmd="usage")                    # cost measured before a later build round
job["usage_round"] = 2; job["tokens"] = 16_000_000
expect(nxt(), "ask", why="budget")
job["tokens"] = 1
expect(nxt(), "spawn", agent="factory-builder")
(jd / "decision.md").write_text("APPROVE\n"); (jd / "report.md").write_text("r")
run_f("round-new", "001-x", "human")
assert not (jd / "decision.md").exists() and (jd / "decision.round2.md").exists() and (jd / "report.round2.md").exists()
run_f("board", "001-x", "set", 'ship.status="parked"', 'dev_server.port=5181')
assert job["ship"]["status"] == "parked" and job["dev_server"]["port"] == 5181
# ---- second-review fixes
(root / "factory/project.md").write_text((root / "factory/project.md").read_text() + "Job budget:           15M\n")
job["rounds"] = [{"n": 1, "kind": "factory", "tree": "T"}, {"n": 2, "kind": "factory", "tree": None, "reviews": {}}]
job["usage_round"] = 2; job["tokens"] = 12_500_000                       # 83% of 15M ("15M" must parse as 15,000,000)
r = nxt(); expect(r, "spawn", agent="factory-builder"); assert "83%" in r["warn"], r
job["tokens"] = 15_000_001
r = nxt(); expect(r, "ask", why="budget"); assert "budget_ok=2" in json.dumps(r["then"]), r
job["budget_ok"] = 2                                                    # the user chose continue: do not ask again
expect(nxt(), "spawn", agent="factory-builder")
job.update(stage="spec", rounds=[], tokens=0)
(jd / "spec.v2.md").write_text("## Open questions\nNone.\n## Options\nnone\n## UI\nno\n")
os.utime(jd / "spec.v2.md", (time.time() + 300, time.time() + 300))
(jd / "preflight.md").write_text("| AC | needs | Status |\n|---|---|---|\n| AC1 | human | was not ready locally, human check |\n| AC2 | test | ready |\n")
expect(nxt(), "run", cmd="round-new")                                   # prose containing 'not ready' in a ready row must not loop
(jd / "preflight.md").write_text("| AC | needs | Status |\n|---|---|---|\n| AC1 | browser | NOT READY: hosted auth |\n")
expect(nxt(), "ask", why="NOT READY")
run_f("board", "001-x", "push", "notes", '{"a":1}')                    # push creates a missing list
assert job["notes"] == [{"a": 1}]
print("ok")
