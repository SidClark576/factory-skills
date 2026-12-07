#!/usr/bin/env python3
"""project.md `Autopilot: yes`: no mid-run stop that a fix round can solve, 5 fix rounds instead of 2, and what only the
user can judge (open questions, options, money, unsure) is decided by Claude and kept for the final review.
Run: python3 test_autopilot.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-auto-"))
jd = root / "factory/jobs/001-x"
(jd / "rounds/1").mkdir(parents=True)
PROJ = "Has UI: no\nSlopcheck: no\nAuth for local checks: hosted\nTest login: none\n"
job = {"id": "001-x", "stage": "spec", "ui": False, "start_tree": "T0", "rounds": [], "reason": ""}


def nxt(auto=True):
    (root / "factory/project.md").write_text(PROJ + ("Autopilot: yes\n" if auto else ""))
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
    p = subprocess.run([sys.executable, F, "next", "001-x"], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout)


def expect(res, do, *bits):
    assert res["do"] == do and all(b in json.dumps(res) for b in bits), (do, bits, res)


# spec: open questions, options, a small job and NOT READY no longer stop the run
(jd / "spec.v1.md").write_text("## Size\nS\n## Open questions\n- Which tab first?\n")
expect(nxt(), "run", "autopilot: answer each open question", "Decided by Claude")
expect(nxt(auto=False), "ask", "open questions")
(jd / "spec.v1.md").write_text("## Size\nS\n## Options\n- A (recommended)\n- B\n")
expect(nxt(), "run", "autopilot: append '## Chosen option'")
(jd / "feature.md").write_text("## Chosen option\nA (autopilot)\n")
(jd / "preflight.md").write_text("AC1 browser: NOT READY (hosted auth)\n")
expect(nxt(), "run", "rewrite each NOT READY line")                   # the S-size question was skipped
expect(nxt(auto=False), "ask", "small (S)")
(jd / "preflight.md").write_text("AC1 browser: human\n")
expect(nxt(), "run", "round-new")


def rounds(n, verdict="PASS"):
    job["stage"] = "review"
    job["rounds"] = [{"n": i, "kind": "factory", "tree": f"T{i}", "reviews": {"security": "PASS", "code": verdict}} for i in range(1, n + 1)]
    d = jd / "rounds" / str(n); d.mkdir(parents=True, exist_ok=True)
    for f in ("diff.patch", "delta.patch", "build.md"):
        (d / f).write_text("")


# review CHANGES: 5 fix rounds under autopilot, 2 without
rounds(3, "CHANGES")                                                     # build + 2 fixes
expect(nxt(), "run", "fix round for code")
expect(nxt(auto=False), "escalate", "after 2 fix rounds")
rounds(6, "CHANGES")                                                     # build + 5 fixes
expect(nxt(), "escalate", "after 5 fix rounds")

# the builder hit its call budget: continue by itself
rounds(2); job["rounds"][-1]["left"] = True
expect(nxt(), "run", "call budget", "round-new 001-x factory")
expect(nxt(auto=False), "ask", "call budget")
job["rounds"][-1]["left"] = False

# approver escalations
job["stage"] = "approve"
dec = jd / "decision.md"
dec.write_text("ESCALATE\n- Escalate because: review (CODE-2 still open)\n")
expect(nxt(), "run", "fix round for the approver's review finding", "round-new 001-x factory")
expect(nxt(auto=False), "escalate")
dec.write_text("ESCALATE\n- Escalate because: money (the plan price changed)\n")
expect(nxt(), "report", "Decided by Claude (autopilot): money")     # only the user can judge it: kept for the final review
dec.write_text("ESCALATE\n- Escalating on the migration path.\n")
expect(nxt(), "run", "without an allowed")                             # no reason: still sent back once first
dec.write_text("ESCALATE\n- Escalate because: not-verified (AC3 needs the hosted app)\n")
expect(nxt(), "report", "not-verified")                                # a fix round can't make a live check runnable
rounds(6); job["stage"] = "approve"
dec.write_text("ESCALATE\n- Escalate because: review (CODE-2)\n")
expect(nxt(), "escalate")                                              # fix cap reached: the user gets it

# the approver's decision reaches the builder of the fix round it asked for
rounds(2); (jd / "decision.round1.md").write_text("ESCALATE\n- Escalate because: missed-problem\n")
job["stage"] = "build"; job["rounds"][-1]["tree"] = None; (jd / "rounds/2/build.md").unlink()
(root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
br = subprocess.run([sys.executable, F, "brief", "001-x", "builder"], cwd=root, capture_output=True, text=True).stdout
assert "approver:" in br and "decision.round1.md" in br, br

# a quick round that leaves work does not auto-continue (no cap counts quick rounds)
rounds(2); job["rounds"][-1].update(kind="quick", left=True)
expect(nxt(), "ask", "call budget")

# a spec still asking at v3 goes to the user
job["stage"] = "spec"; job["rounds"] = []
(jd / "spec.v3.md").write_text("## Open questions\n- Still unclear?\n")
expect(nxt(), "ask", "open questions")
(jd / "spec.v3.md").unlink()

# report: a money/unsure/not-verified escalation must carry its Decided-by-Claude check
job["stage"] = "report"; job["handchecks_v"] = 2; job["human_checks"] = []
dec.write_text("ESCALATE\n- Escalate because: money (price changed)\n"); (jd / "report.md").write_text("r")
(jd / "handchecks.md").write_text("## Verified by Claude\n- AC1: tests pass\n")
expect(nxt(), "run", "Decided by Claude (autopilot)")
expect(nxt(auto=False), "done")
# fast lane: an allowlisted, low-risk diff with every review PASS and green checks skips the approver (autopilot only)
for f in jd.glob("decision*.md"): f.unlink()
job["human_checks"] = []
rounds(2); r_ = jd / "rounds/2"
def diff(*ps): (r_ / "diff.patch").write_text("".join(f"diff --git a/{p} b/{p}\n" for p in ps))
diff("src/components/Badge.tsx", "src/app/(app)/dashboard/inventory/useInventory.ts", "lib/inventory/suppliers.ts",
     "__tests__/lib/inventory/suppliers.test.ts", "DESIGN.md")
(r_ / "checks.md").write_text("lint=pass test=pass build=pass")
expect(nxt(), "run", "fast lane")
assert nxt(auto=False)["agents"][0]["role"] == "approver"
for risky in ("src/app/api/items/route.ts", "supabase/migrations/1_x.sql", "package.json", "lib/auth.ts", "app/(client)/account/actions.ts",
              "lib/db.ts", "lambda/index.py", "scripts/seed.sh", "lib/pricing.ts", "tsconfig.json", ".github/workflows/ci.yml",
              ".env.local", "requirements.txt", "pyproject.toml", "jest.config.js"):
    diff("src/components/Badge.tsx", risky)
    assert nxt()["agents"][0]["role"] == "approver", risky              # one risky path keeps the approver
diff("src/components/Badge.tsx")
(r_ / "checks.md").write_text("lint=pass test=fail build=pass")
assert nxt()["agents"][0]["role"] == "approver"                         # red checks keep the approver
(r_ / "checks.md").write_text("lint=pass test=pass build=pass")
(jd / "decision.round1.md").write_text("ESCALATE\n- Escalate because: review\n")
assert nxt()["agents"][0]["role"] == "approver"                         # the approver asked for this fix: it checks it
(jd / "decision.round1.md").unlink()
job["human_checks"] = ["Decided by Claude (autopilot): money, price changed"]
assert nxt()["agents"][0]["role"] == "approver"
job["human_checks"] = []
(r_ / "diff.patch").write_text("")
assert nxt()["agents"][0]["role"] == "approver"                         # no diff recorded: not low risk
(r_ / "checks.md").unlink()

# auto-ship: report written and lint clean -> ship once (the flag is set before any precondition); never twice
job["stage"] = "report"; job["human_checks"] = []
dec.write_text("APPROVE\n- fast lane: checks green\n")
expect(nxt(), "run", "autopilot ship: run /factory ship 001-x", "autoship_tried=true")
expect(nxt(auto=False), "done")
job["autoship_tried"] = True
expect(nxt(), "done")                                                   # a ship that stopped before committing does not loop
job.pop("autoship_tried"); job["ship_started"] = "2026-11-04T00:00:00Z"
expect(nxt(), "done")
# fast lane, cut 1: no spec-writer when intake marked the job "Lane: fast" (autopilot only)
for f in jd.glob("spec*.md"): f.unlink()
job["stage"] = "intake"; job["rounds"] = []
(jd / "feature.md").write_text("# Copy tweak\nLane: fast\n")
expect(nxt(), "run", "no spec-writer")
assert nxt(auto=False)["agents"][0]["role"] == "spec-writer"
(jd / "feature.md").write_text("# Auth change\n")
assert nxt()["agents"][0]["role"] == "spec-writer"                     # not marked fast: the spec-writer runs

# fast lane, cut 2: one reviewer; code also does the UI pass, uiux auto-passes
PROJ = PROJ.replace("Has UI: no", "Has UI: yes")
job["stage"] = "review"; job["ui"] = False
job["rounds"] = [{"n": 1, "kind": "factory", "tree": "T1", "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]
d1 = jd / "rounds/1"; d1.mkdir(parents=True, exist_ok=True)
for f in ("diff.patch", "delta.patch"):
    (d1 / f).write_text("diff --git a/src/components/Badge.tsx b/src/components/Badge.tsx\n")
(d1 / "build.md").write_text("b"); job["checkpoint"] = True
(d1 / "gate.md").write_text("GATE: PASS\n"); (d1 / "slow-checks.md").write_text("SLOW: PASS\n")
r = nxt()
assert [x["role"] for x in r["agents"]] == ["code"] and "also autopasses" in r["then"][-2] and "uiux" in r["then"][-2], r
assert "also: ~/.claude/agents/factory-uiux.md" in r["agents"][0]["prompt"], r["agents"][0]["prompt"]
assert sorted(x["role"] for x in nxt(auto=False)["agents"]) == ["code", "uiux"]
(d1 / "code.md").write_text("VERDICT: PASS\nFalse alarms: 0\n")
(root / "factory/project.md").write_text(PROJ + "Autopilot: yes\n"); (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
rd_ = json.loads(subprocess.run([sys.executable, F, "review-done", "001-x"], cwd=root, capture_output=True, text=True).stdout)
assert rd_["verdicts"].get("uiux") == "n/a" and "covered UI" in (d1 / "uiux.md").read_text(), rd_
# the autopass needs low-risk paths: a risky path in the same round keeps the UI review (review-done waits for it)
(d1 / "uiux.md").unlink()
job["rounds"][0]["reviews"]["uiux"] = "pending"
(d1 / "diff.patch").write_text("diff --git a/src/components/Badge.tsx b/src/components/Badge.tsx\ndiff --git a/lib/auth.ts b/lib/auth.ts\n")
(root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
rd_ = json.loads(subprocess.run([sys.executable, F, "review-done", "001-x"], cwd=root, capture_output=True, text=True).stdout)
assert "uiux" in rd_["missing"] and not (d1 / "uiux.md").exists(), rd_
# an open UI finding from the last full review keeps the UI reviewer, even on a low-risk fix round
(d1 / "diff.patch").write_text("diff --git a/src/components/Badge.tsx b/src/components/Badge.tsx\n")
job["rounds"] = [{"n": 1, "kind": "factory", "tree": "T1", "reviews": {"security": "n/a", "code": "PASS", "uiux": "CHANGES"}},
                 {"n": 2, "kind": "factory", "tree": "T2", "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]
d2 = jd / "rounds/2"; d2.mkdir(parents=True, exist_ok=True)
for f in ("diff.patch", "delta.patch"):
    (d2 / f).write_text("diff --git a/src/components/Badge.tsx b/src/components/Badge.tsx\n")
(d2 / "build.md").write_text("b")
(d2 / "gate.md").write_text("GATE: PASS\n"); (d2 / "slow-checks.md").write_text("SLOW: PASS\n")
for f in ("code.md", "uiux.md", "security.md"):
    (d2 / f).unlink(missing_ok=True)
assert sorted(x["role"] for x in nxt()["agents"]) == ["code", "uiux"]
# chaining: a shipped job whose PR exists and whose feature has a next phase waits for the merge, then starts that line
job["stage"] = "shipped"; job["ship"] = {"pr_url": "https://github.com/o/r/pull/42"}
(root / "factory/backlog.md").write_text("# Backlog\n- [ ] Phase 2: totals (from 001-x)\n")
expect(nxt(), "done")                                                   # shipped before autopilot reports: never chains
job["autoship_tried"] = True
(root / "factory/backlog.md").write_text("# Backlog\n- [x] Phase 1 (001-x)\n- [ ] Other work (from 000-y)\n- [ ] Lookalike (from 001-xy)\n"
                                        "- [ ] Phase 2: totals (from 001-x)\n- [ ] Phase 3: export (from 001-x)\n")
r = nxt()
expect(r, "run", "PR #42 is merged", "/factory Phase 2: totals (from 001-x)", "chained=true", "REMIND", "Never start it")
assert "chain_root" not in json.dumps(r), "the chain starts nothing, so no new job records a root"
assert "Lookalike" not in json.dumps(r) and "Other work" not in json.dumps(r)   # the feature's own line, not the first one
expect(nxt(auto=False), "done")
job["chained"] = True
expect(nxt(), "done")                                                   # once only
job.pop("chained"); job["ship"] = {"pr_url": ""}
expect(nxt(), "done")                                                   # commit-only ship: no PR to wait on, no chain
# multi-hop: phase 2's job carries the root id, so phase 3 follows it; a line another job already owns is skipped
job["ship"] = {"pr_url": "https://github.com/o/r/pull/43"}
job["chain_root"] = "001-x"; job["chain_line"] = "Phase 2: totals (from 001-x)"
expect(nxt(), "run", "/factory Phase 3: export (from 001-x)")
(root / "factory/backlog.md").write_text("# Backlog\n- [ ] Other work (from 000-y)\n")
expect(nxt(), "done")                                                   # no next phase of this feature
# health says a chain is waiting on the user's merge (the background poll may not outlive its session)
(root / "factory/backlog.md").write_text("# Backlog\n- [ ] Phase 3: export (from 001-x)\n")
job["updated"] = "2026-01-01T00:00:00Z"
(root / "factory/project.md").write_text(PROJ + "Autopilot: yes\n"); (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
h = subprocess.run([sys.executable, F, "health"], cwd=root, capture_output=True, text=True).stdout
assert "waits for your merge of PR #43" in h and "/factory Phase 3: export" in h, h
# with gh saying merged (a fake gh on PATH), health says the next phase is ready to start; closed ends the chain
fake = root / "bin"; fake.mkdir(exist_ok=True)
for state, bit in (("MERGED", "PR #43 is merged, but its next phase has not started: /factory Phase 3"), ("CLOSED", "closed unmerged")):
    (fake / "gh").write_text(f"#!/bin/sh\necho {state}\n"); (fake / "gh").chmod(0o755)
    env = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"}
    h = subprocess.run([sys.executable, F, "health"], cwd=root, capture_output=True, text=True, env=env).stdout
    assert bit in h, h
# health --json: only an idle agent stage (not intake) and a merged chain get an `act` autoresume may start; never report
def acts(stage, lock=False, gh=None):
    job.update(stage=stage, updated="2026-01-01T00:00:00Z")
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
    lk = root / "factory/.lock"
    lk.write_text(json.dumps({"session": "s", "job": "001-x", "heartbeat": "2026-01-01T00:00:00Z"})) if lock else lk.unlink(missing_ok=True)
    e = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"}
    (fake / "gh").write_text(f"#!/bin/sh\necho {gh or 'OPEN'}\n")
    out = json.loads(subprocess.run([sys.executable, F, "health", "--json"], cwd=root, capture_output=True, text=True, env=e).stdout)
    return [(x["act"], x["takeover"]) for x in out["stuck"]]
assert acts("intake") == [(None, False)]
assert acts("build") == [("/factory resume 001-x", False)]
assert acts("review", lock=True) == [("/factory resume 001-x", True)]
assert acts("report") == [(None, False)] and acts("needs-human") == [(None, False)]
assert acts("shipped") == [(None, False)]                              # waiting on the merge
assert acts("shipped", gh="MERGED") == [("/factory Phase 3: export (from 001-x)", False)]
assert acts("shipped", gh="CLOSED") == [(None, False)]
print("ok")
