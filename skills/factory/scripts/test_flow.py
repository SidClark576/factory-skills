#!/usr/bin/env python3
"""Throwaway-repo checks for the 2026-10-22 flow changes: stage minutes, the handchecks gate, build-done, review-done,
persistent agents and the doctor's test-command warning. Run: python3 test_flow.py"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-flow-"))
home = Path(tempfile.mkdtemp(prefix="factory-home-"))
ENV = {**os.environ, "HOME": str(home)}


def sh(*a):
    return subprocess.run(a, cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def f(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True, env=ENV)
    return p.returncode, p.stdout.strip()


def fj(*a):
    rc, out = f(*a)
    assert rc in (0, 1), out
    return json.loads(out)


def board():
    return json.loads((root / "factory/board.json").read_text())["jobs"][0]


def save(job):
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))


sh("git", "init", "-q", "-b", "feat/x")
sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
(root / ".gitignore").write_text("/factory/\n"); (root / "src").mkdir(); (root / "src/a.ts").write_text("a\n")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
jd = root / "factory/jobs/001-x"; (jd / "rounds/1").mkdir(parents=True); (jd / "baseline.md").write_text("")
proj = "Has UI: yes\nSlopcheck: no\nAuth for local checks: hosted\nEscalate paths: src/auth/**\n"
(root / "factory/project.md").write_text(proj)
t0 = sh("git", "write-tree")
job = {"id": "001-x", "branch": "feat/x", "stage": "build", "ui": False, "start_tree": t0, "reviewed_tree": t0, "started": "2026-10-22T00:00:00Z",
       "rounds": [{"n": 1, "kind": "factory", "tree": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}],
       "human_checks": [], "false_alarms": {}, "stage_log": [{"stage": "intake", "at": "2026-10-22T00:00:00Z"}]}
save(job)

# ---- stage_log: every stage change is stamped
assert f("board", "001-x", "set", 'stage="review"')[0] == 0
assert [e["stage"] for e in board()["stage_log"]] == ["intake", "review"], board()["stage_log"]
sys.path.insert(0, str(Path(F).parent)); import fctl
tot, per = fctl._minutes({"started": "2026-10-22T00:00:00Z", "stage_log": [
    {"stage": "intake", "at": "2026-10-22T00:00:00Z"}, {"stage": "build", "at": "2026-10-22T00:10:00Z"},
    {"stage": "report", "at": "2026-10-22T00:40:00Z"}, {"stage": "shipped", "at": "2026-10-22T02:00:00Z"}]})
assert tot == 40 and per["intake"] == 10 and per["build"] == 30 and "shipped" not in per, (tot, per)
tot, per = fctl._minutes({"started": "2026-10-22T00:00:00Z", "ship_started": "2026-10-22T01:30:00Z", "stage_log": [
    {"stage": "intake", "at": "2026-10-22T00:00:00Z"}, {"stage": "report", "at": "2026-10-22T00:40:00Z"},
    {"stage": "shipped", "at": "2026-10-22T02:00:00Z"}]})
assert tot == 40 and per["report"] == 50 and per["ship"] == 30, (tot, per)
assert fctl._model({"id": "x", "rounds": []}, "spec-writer") == "opus"
_, per = fctl._minutes({"started": "2026-10-22T00:00:00Z", "ship_started": "2026-10-22T01:30:00Z", "stage_log": [
    {"stage": "intake", "at": "2026-10-22T00:00:00Z"}, {"stage": "shipped", "at": "2026-10-22T01:00:00Z"}]})
assert per["ship"] == 0 and "report" not in per, per

# ---- build-done: tree, patches, checks line, unexpected file, in one call
job = board(); job["stage"] = "build"; save(job)
(root / "src/a.ts").write_text("a2\n"); (root / "src/b.ts").write_text("b\n")
(jd / "rounds/1/build.md").write_text("## Changes\nsrc/a.ts — edit\nChecks: lint=pass test=pass build=n/a\nSlopcheck: 3\nFlaky: none\n")
r = fj("build-done", "001-x")
assert r["unexpected"] == ["src/b.ts"] and r["checks"].startswith("lint=pass") and r["delta_files"] == 2, r
rd = board()["rounds"][0]
assert rd["tree"] and rd["checks"] == "lint=pass test=pass build=n/a" and "flaky" not in rd, rd
assert (jd / "rounds/1/delta.patch").exists() and (jd / "rounds/1/diff.paths").exists()

# ---- review-done: autopass uiux (no UI file in delta), verdicts, resend once, missing -> attempts
(jd / "rounds/1/security.md").write_text("VERDICT: PASS\nFalse alarms: 2\nDisproved: 5\n")
(jd / "rounds/1/code.md").write_text("looks fine to me\n")                  # malformed
r = fj("review-done", "001-x")
assert r["verdicts"]["uiux"] == "n/a" and r["verdicts"]["security"][0] == "PASS" and r["resend"] == {"code": "unparseable"}, r
j = board()
assert j["rounds"][0]["reviews"] == {"security": "PASS", "code": "pending", "uiux": "n/a"} and j["false_alarms"]["security"] == 2 and j["disproved"]["security"] == 5, j
assert j["reviewed_tree"] == t0                                             # not moved while a review is still open
r = fj("review-done", "001-x")                                              # second bad file: counts as CHANGES
assert r["verdicts"]["code"] == ["CHANGES", ["unparseable review"]] and not r["resend"], r
assert board()["reviewed_tree"] == board()["rounds"][0]["tree"]
j = board(); j["rounds"][0]["reviews"]["code"] = "pending"; save(j); (jd / "rounds/1/code.md").unlink()
r = fj("review-done", "001-x")
assert r["missing"] == ["code"] and board()["attempts"]["code-1"] == 1, r

# ---- handchecks gate: report and needs-human cannot finish without usable steps
V = "## Verified by Claude\n- AC1: list renders (rounds/1/shots/checkpoint-320.png)\n"
j = board(); j["stage"] = "report"; j["human_checks"] = ["AC2: open /x"]; j["handchecks_v"] = 2; save(j)  # as job-new writes it
(jd / "report.md").write_text("r")
x = fj("next", "001-x"); assert x["do"] == "run" and x["cmd"] == "handchecks 001-x" and x["problems"] == ["handchecks.md missing"], x
(jd / "handchecks.md").write_text("# Hand checks\n## 1. Open x\nLook at it.\n")
x = fj("next", "001-x"); assert x["do"] == "run" and len(x["problems"]) == 4 and "no '## Verified by Claude' list" in x["problems"], x
assert f("handchecks", "001-x")[0] == 1
(jd / "handchecks.md").write_text(V + "## 1. Open x\n1. Open http://localhost:5180/x\nExpected: the list.\nDo not tick if it is empty.\n## Clean up\nnothing\n")
assert fj("next", "001-x") == {"do": "done", "stage": "report"}
assert f("handchecks", "001-x") == (0, '{"ok": true, "problems": []}')
# a done step or a CI step is not a hand check; After merge needs numbered steps
(jd / "handchecks.md").write_text(V + "## 1. SQL on staging (done)\n1. x\nExpected: y\nDo not tick if z\n## After merge\nApply it.\n")
p_ = json.loads(f("handchecks", "001-x")[1])["problems"]
assert any("Verified by Claude (ship waits" in q for q in p_) and "After merge: no numbered steps" in p_, p_
(jd / "handchecks.md").write_text(V + "## 1. CI green on the PR\n1. x\nExpected: y\nDo not tick if z\n")
assert any("ship waits for CI" in q for q in json.loads(f("handchecks", "001-x")[1])["problems"])
j = board(); j["stage"] = "needs-human"; j["human_checks"] = []; save(j); (jd / "handchecks.md").unlink()
assert fj("next", "001-x")["do"] == "run"                                   # escalated: steps first, then the approve question
(jd / "handchecks.md").write_text(V + "## 1. Read the diff\n1. git diff -- src/a.ts\nExpected: no auth change.\nDon't tick if it changes auth.\n")
assert fj("next", "001-x")["why"] == "needs-human"
j = board(); j["stage"] = "report"; j["human_checks"] = []; save(j); (jd / "handchecks.md").unlink()
assert fj("next", "001-x")["problems"] == ["handchecks.md missing"]         # nothing needs the user: Verified by Claude is still written
(jd / "handchecks.md").write_text(V + "## After merge\n1. Apply the migration to the hosted project.\n")
assert fj("next", "001-x") == {"do": "done", "stage": "report"}             # zero checks for the user: ship is not blocked
(jd / "handchecks.md").write_text(V + "## 1. Rotate the CI secret in GitHub\n1. x\nExpected: y\nDo not tick if z\n")
j = board(); j["human_checks"] = ["CI secret"]; save(j)
assert f("handchecks", "001-x")[0] == 0                                     # a CI task that needs the user is fine; only "CI green" is not
# a job from before the three-part file keeps the old rules: no Verified list needed, no file when nothing needs the user
j = board(); j.pop("handchecks_v"); j["human_checks"] = []; save(j); (jd / "handchecks.md").unlink()
assert fj("next", "001-x") == {"do": "done", "stage": "report"}
(jd / "handchecks.md").write_text("## 1. Open x\n1. Open it\nExpected: the list.\nDo not tick if empty.\n")
assert f("handchecks", "001-x")[0] == 0
j = board(); j["handchecks_v"] = 2; save(j)

# ---- persistent agents: resume under the cap, fresh over it, fresh security on an escalate path, never the approver
top = sh("git", "rev-parse", "--show-toplevel")
sess = home / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", top) / "s1"
(sess / "subagents").mkdir(parents=True); (sess.parent / "s1.jsonl").write_text("{}\n")


def transcript(aid, ctx):
    (sess / "subagents" / f"agent-{aid}.jsonl").write_text(json.dumps({"type": "assistant", "message": {"usage": {
        "input_tokens": 10, "cache_read_input_tokens": ctx - 10, "cache_creation_input_tokens": 0}}}) + "\n")


transcript("abuild1", 80_000); transcript("abuild2", 200_000); transcript("asec1", 50_000)
j = board(); j["stage"] = "build"; j["rounds"].append({"n": 2, "kind": "factory", "tree": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}})
j["agents"] = {"builder": "abuild1", "security": "asec1"}; j["usage_round"] = 2; save(j)
(jd / "rounds/2").mkdir()
x = fj("next", "001-x"); a = x["agents"][0]
assert "resume" not in a and "record" not in a, x                           # Agents: not set -> today's behaviour
(root / "factory/project.md").write_text(proj + "Agents: persistent\n")
a = fj("next", "001-x")["agents"][0]
assert a["resume"] == "abuild1" and a["context"] == 80_000 and a["prompt"].startswith("Next round of the same job"), a
j = board(); j["agents"]["builder"] = "abuild2"; save(j)
a = fj("next", "001-x")["agents"][0]
assert "resume" not in a and a["record"] == "agents.builder", a             # 200k > 120k cap: fresh, and its id replaces the old one
j = board(); j["agents"]["builder"] = "gone99"; save(j)
assert fj("next", "001-x")["agents"][0]["record"] == "agents.builder"      # transcript gone: fresh
sys.path.insert(0, str(Path(F).parent))
os.chdir(root); os.environ["HOME"] = str(home); fctl.HOME = home / ".claude"
j = board()
assert fctl._agent_entry(j, "security")["resume"] == "asec1"
(jd / "rounds/2/delta.paths").write_text("src/auth/login.ts\0")
assert "resume" not in fctl._agent_entry(j, "security")                     # escalate path: security is fresh
assert set(fctl._agent_entry(j, "approver")) == {"agent", "role", "model", "prompt"}

# ---- review fixes: database counted, Left asks, autopass-only runs review-done, rework moves handchecks aside
(root / "factory/project.md").write_text(proj)
j = board(); j["stage"] = "review"; j["agents"] = {}
j["rounds"][1].update(tree=j["rounds"][0]["tree"], reviews={"security": "pending", "code": "pending", "uiux": "pending"}); save(j)
(jd / "rounds/2/delta.paths").write_text("supabase/migrations/1.sql\0"); (jd / "rounds/2/delta.patch").write_text(""); (jd / "rounds/2/diff.patch").write_text("")
(jd / "rounds/2/build.md").write_text("b")
(jd / "rounds/2" / "gate.md").write_text("GATE: PASS\n"); (jd / "rounds/2" / "slow-checks.md").write_text("SLOW: PASS\n")
x = fj("next", "001-x")
assert "database" in [a["role"] for a in x["agents"]] and x["then"][0] == 'rounds.1.reviews.database="pending"', x
assert f("board", "001-x", "set", 'rounds.1.reviews.database="pending"')[0] == 0
r = fj("review-done", "001-x"); assert "database" in r["missing"] and board()["attempts"]["database-2"] == 1, r
(jd / "rounds/2/delta.paths").write_text("docs/a.md\0")
j = board(); j["rounds"][1]["reviews"] = {"security": "PASS", "code": "PASS", "uiux": "pending"}; save(j)
assert fj("next", "001-x") == {"do": "run", "what": "autopass uiux (no reviewer needed)", "cmd": "review-done 001-x"}
fj("review-done", "001-x"); assert board()["reviewed_tree"] == board()["rounds"][1]["tree"]
j = board(); j["stage"] = "build"; j["rounds"][1].update(tree=None, reviews={"security": "pending", "code": "pending", "uiux": "pending"}); save(j)
(jd / "rounds/2/build.md").write_text("## Changes\nsrc/a.ts\n## Left\n- wire the button\nChecks: lint=pass test=pass build=pass\n")
assert fj("build-done", "001-x")["left"] is True
x = fj("next", "001-x"); assert x["do"] == "ask" and "call budget" in x["why"], x
(jd / "handchecks.md").write_text("## 1. old\n"); (jd / "decision.resent.md").write_text("ESCALATE\n")
j = board(); j.update(human_task_id="ht_1", checks_done=True); save(j)         # the old bb Human task belongs to the old report
assert f("round-new", "001-x", "human")[0] == 0 and not (jd / "handchecks.md").exists() and (jd / "handchecks.round2.md").exists()
assert "human_task_id" not in board() and "checks_done" not in board()
assert not (jd / "decision.resent.md").exists()                              # a new round gets its own one resend

# ---- doctor: a pipeline repo without commands.test gets a warning, never a problem
sh("git", "remote", "add", "no-mistakes", "/nonexistent")
d = fj("doctor"); assert any("commands.test" in w for w in d.get("warnings", [])), d
(root / ".no-mistakes.yaml").write_text("# gate\ncommands:\n  lint: npm run lint\n  test: npx jest --no-coverage\n")
assert "warnings" not in fj("doctor")                                       # no package.json: not a Node repo, no install check
(root / "package.json").write_text("{}")                                    # a Node repo: the fresh no-mistakes worktree has no node_modules
d = fj("doctor"); assert any("no lockfile install" in w and "`npx`" in w for w in d.get("warnings", [])), d
(root / ".no-mistakes.yaml").write_text("commands:\n  test: npx jest && npm ci\n")             # install after the runner is too late
assert any("no lockfile install" in w for w in fj("doctor").get("warnings", []))
(root / ".no-mistakes.yaml").write_text("commands:\n  test: pnpm install && npx jest\n")       # no frozen lockfile: not a lockfile install
assert any("no lockfile install" in w for w in fj("doctor").get("warnings", []))
(root / ".no-mistakes.yaml").write_text("commands:\n  test: |\n    npm run lint\n    npm ci\n")  # block scalar: lines read in order
assert any("`npm run`" in w for w in fj("doctor").get("warnings", []))
for ok in ("npm ci --prefer-offline --no-audit --no-fund && npx jest --no-coverage", "pnpm install --frozen-lockfile && npx vitest run",
           "yarn install --immutable && npm test", "bun install --frozen-lockfile && npm run test"):
    (root / ".no-mistakes.yaml").write_text(f"commands:\n  test: {ok}\n")
    assert "warnings" not in fj("doctor"), ok
(root / "package.json").unlink()
print("ok")
