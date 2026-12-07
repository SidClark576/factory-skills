#!/usr/bin/env python3
import json, os, subprocess, sys, tempfile, time
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-gate-")).resolve()
ENV = {**os.environ, "HOME": str(root / "home")}


def sh(*a):
    return subprocess.run(a, cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def f(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True, env=ENV)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout.strip()


def fj(*a):
    return json.loads(f(*a))


sh("git", "init", "-q", "-b", "feat/x")
sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
(root / ".gitignore").write_text("/factory/\n"); (root / "src").mkdir(); (root / ".github/workflows").mkdir(parents=True)
(root / "src/a.ts").write_text("a\n"); (root / "src/a.test.ts").write_text('it("a", () => {})\n'); (root / "src/old.test.ts").write_text("x\n")
(root / "tsconfig.json").write_text("{}\n"); (root / ".github/workflows/ci.yml").write_text("on: push\n")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
jd = root / "factory/jobs/001-x"; rd = jd / "rounds/1"; rd.mkdir(parents=True)
for name in ("lint", "test", "build", "e2e"):
    (root / f"factory/{name}.sh").write_text("exit 0\n")
PROJ = ("Has UI: no\nSlopcheck: no\nCheck command: lint: sh factory/lint.sh · test: sh factory/test.sh (unit) · build: sh factory/build.sh"
        " · e2e: sh factory/e2e.sh (Playwright, needs supabase start)\n")
(root / "factory/project.md").write_text(PROJ)
(jd / "baseline.md").write_text("- lint: pass\n- test: FAIL, 1 suite, pre-existing:\n  - src/old.test.ts\n")
(jd / "feature.md").write_text("f\n")
t0 = f("snapshot")
job = {"id": "001-x", "branch": "feat/x", "stage": "build", "ui": False, "start_tree": t0, "reviewed_tree": t0,
       "rounds": [{"n": 1, "kind": "factory", "tree": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]}


def save():
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))


def gate(change=lambda: None):
    sh("git", "reset", "-q", "--hard"); sh("git", "clean", "-fdq", "-e", "factory")
    change()
    job["rounds"][-1]["tree"] = f("snapshot"); save()
    out = fj("gate", "001-x")
    return out, (jd / "rounds" / str(job["rounds"][-1]["n"]) / "gate.md").read_text()


def nxt():
    save()
    return fj("next", "001-x")


sys.path.insert(0, str(Path(F).parent)); import fctl
os.chdir(root)
assert fctl._check_parts() == ([("lint", "sh factory/lint.sh"), ("test", "sh factory/test.sh")],
                               [("build", "sh factory/build.sh"), ("e2e", "sh factory/e2e.sh")]), fctl._check_parts()
(root / "factory/project.md").write_text("Check command: lint: npm run lint && npx tsc --noEmit · test: npm test (Vitest) and supabase test db (pgTAP, needs "
                                         "supabase start) · build: npm run build · e2e: npm run test:e2e (Playwright + axe, needs supabase start)\n")
assert fctl._check_parts() == ([("lint", "npm run lint && npx tsc --noEmit"), ("test", "npm test")],
                               [("test", "supabase test db"), ("build", "npm run build"), ("e2e", "npm run test:e2e")]), fctl._check_parts()
(root / "factory/project.md").write_text("Check command: lint: a · test: b · e2e: c\nFast check: lint: a\n")
assert fctl._check_parts() == ([("lint", "a")], [("test", "b"), ("e2e", "c")]), fctl._check_parts()
(root / "factory/project.md").write_text(PROJ)

save()
assert nxt()["do"] == "spawn" and (rd / "build.md").write_text("b") and nxt()["cmd"] == "build-done 001-x"

out, md = gate(lambda: (root / "src/b.ts").write_text("b\n") and (root / "vitest.config.ts").write_text("x\n"))
assert out["gate"] == "PASS" and md.startswith("GATE: PASS") and "fail" not in md.lower(), md

out, md = gate(lambda: (root / "tsconfig.json").write_text('{"strict": false}\n'))
assert out["gate"] == "FAIL" and out["blocking"] == ["protected path modified: tsconfig.json"] and "BLOCKING: protected path modified: tsconfig.json" in md, md
r = nxt()
assert r["do"] == "ask" and "accepted_paths" in r["then"][1], r
(root / "factory/project.md").write_text(PROJ + "Autopilot: yes\n")
r = nxt()
assert r["do"] == "run" and r["cmd"] == "round-new 001-x factory" and "gate" in r["what"], r
(root / "factory/project.md").write_text(PROJ)

out, md = gate(lambda: (root / ".github/workflows/ci.yml").unlink())
assert out["blocking"] == ["protected path deleted: .github/workflows/ci.yml"], out

out, md = gate(lambda: (root / "src/a.test.ts").write_text('it.skip("a", () => {})\n'))
assert out["gate"] == "FAIL" and out["blocking"] == ["test weakened: src/a.test.ts"] and "it.skip(" in md, md
out, md = gate(lambda: (root / "src/my dir").mkdir() or (root / "src/my dir/b c.test.ts").write_text('xit("a", () => {})\n'))
assert out["blocking"] == ["test weakened: src/my dir/b c.test.ts"], out
out, md = gate(lambda: (root / "src/a.test.ts").unlink())
assert out["blocking"] == ["test file deleted: src/a.test.ts"], out
out, md = gate(lambda: (root / "src/sub").mkdir() or (root / "src/a.test.ts").rename(root / "src/sub/a.test.ts"))
assert out["gate"] == "PASS", out

(jd / "feature.md").write_text("f\nOwnership: yes\n")
out, md = gate(lambda: (root / "tsconfig.json").write_text('{"strict": false}\n') and (root / "src/a.test.ts").write_text('it.only("a", () => {})\n'))
assert out["blocking"] == ["test weakened: src/a.test.ts"] and "reported, allowed: protected path modified: tsconfig.json" in md, md
out, md = gate(lambda: (root / "tsconfig.json").write_text('{"strict": false}\n'))
assert out["gate"] == "PASS" and "reported, allowed: protected path modified: tsconfig.json" in md, md
(jd / "feature.md").write_text("f\n")
job["accepted_paths"] = ["tsconfig.json"]
assert gate(lambda: (root / "tsconfig.json").write_text('{"strict": false}\n'))[0]["gate"] == "PASS"
job.pop("accepted_paths")

(root / "factory/test.sh").write_text("echo 'FAIL src/old.test.ts'; exit 1\n")
out, md = gate()
assert out["gate"] == "PASS" and "in baseline.md (not counted): src/old.test.ts" in md, md
(root / "factory/test.sh").write_text("echo 'FAIL src/old.test.ts'; echo ' FAIL  src/a.test.ts > a'; echo ' ✓ src/failover.test.ts'; echo line >> factory/runs; exit 1\n")
out, md = gate()
assert out["gate"] == "FAIL" and out["new"] == ["test"] and "new against baseline: src/a.test.ts" in md and "## Output: test" in md, md
assert (root / "factory/runs").read_text().count("line") == 2, "a new failure is rerun once"
(root / "factory/test.sh").write_text("echo 'FAIL lib/old.test.ts'; echo 'FAIL src/cold.test.ts'; exit 1\n")
out, md = gate()
assert "new against baseline: lib/old.test.ts, src/cold.test.ts" in md, md
(jd / "baseline.md").write_text("- test: FAIL\n  - old.test.ts:12 times out\n")
(root / "factory/test.sh").write_text("echo 'FAIL src/old.test.ts'; exit 1\n")
assert gate()[0]["gate"] == "PASS"
(root / "factory/test.sh").write_text("test -f factory/once && exit 0; touch factory/once; echo 'FAIL src/a.test.ts'; exit 1\n")
out, md = gate()
assert out["gate"] == "PASS" and "flaky, passed on a rerun: src/a.test.ts" in md, md
(root / "factory/lint.sh").write_text("echo 'error: unused variable'; exit 1\n")
out, md = gate()
assert out["new"] == ["lint"] and "unused variable" in md, md
(root / "factory/lint.sh").write_text("exit 0\n"); (root / "factory/test.sh").write_text("exit 0\n")

job["rounds"] = [{"n": i, "kind": "factory", "tree": t0, "reviews": {"code": "pending"}} for i in (1, 2, 3)]
(jd / "rounds/3").mkdir(); (jd / "rounds/3/build.md").write_text("b"); (jd / "rounds/3/gate.md").write_text("GATE: FAIL\n")
r = nxt()
assert r["do"] == "escalate" and "gate still fails after 2 fix rounds" in r["reason"], r

job["rounds"] = [{"n": 1, "kind": "factory", "tree": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]
(rd / "gate.md").unlink()
(root / "factory/e2e.sh").write_text("sleep 1; echo $FACTORY_E2E_PORT > factory/port\n")
sh("git", "reset", "-q", "--hard"); sh("git", "clean", "-fdq", "-e", "factory"); (root / "src/api").mkdir(); (root / "src/api/b.ts").write_text("b\n")
(rd / "build.md").write_text("## Changes\n- src/api/b.ts\n")
save(); f("build-done", "001-x"); job = json.loads((root / "factory/board.json").read_text())["jobs"][0]
r = nxt()
assert r["do"] == "run" and r["cmd"] == "gate 001-x", r
assert fj("gate", "001-x")["gate"] == "PASS"
r = nxt()
assert r["do"] == "run" and r["cmd"] == "slow 001-x", r
assert fj("slow", "001-x")["slow"] == "started"
r = nxt()
assert r["do"] == "spawn" and [a["role"] for a in r["agents"]] == ["security", "code"], r
assert all("gate: factory/jobs/001-x/rounds/1/gate.md" in a["prompt"] for a in r["agents"]), r
job["rounds"][0]["reviews"] = {"security": "PASS", "code": "PASS", "uiux": "n/a"}
(rd / "slow-checks.md").unlink(missing_ok=True)
r = nxt()
assert r["do"] == "run" and r["cmd"] == "slow 001-x --wait", r
assert fj("slow", "001-x", "--wait")["slow"] == "PASS"
port = int((root / "factory/port").read_text())
assert 5200 <= port < 5300 and "SLOW: PASS" in (rd / "slow-checks.md").read_text() and not (rd / "slow-checks.pid").exists()
r = nxt()
assert r["do"] == "spawn" and r["agents"][0]["role"] == "approver", r
assert "checks: factory/jobs/001-x/rounds/1/slow-checks.md" in r["agents"][0]["prompt"] and "gate: factory/jobs/001-x/rounds/1/gate.md" in r["agents"][0]["prompt"], r

(rd / "slow-checks.md").unlink()
(root / "factory/e2e.sh").write_text("echo '  ✘  1 [chromium] › e2e/auth.spec.ts:12:5 › signs in'; exit 1\n")
assert fj("slow", "001-x", "--wait")["slow"] == "FAIL" and "new against baseline: e2e/auth.spec.ts" in (rd / "slow-checks.md").read_text()
r = nxt()
assert r["do"] == "run" and r["cmd"] == "round-new 001-x factory" and "slow-checks" in r["what"], r
(root / "factory/e2e.sh").write_text("sleep 30\n"); (rd / "slow-checks.md").unlink()
fj("slow", "001-x"); time.sleep(1)
pid = int((rd / "slow-checks.pid").read_text())
assert fctl._slow_pid(rd) == pid
save(); f("round-new", "001-x", "factory"); time.sleep(1)
assert subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout.count("fctl.py") == 0 and not (rd / "slow-checks.pid").exists()
(rd / "slow-checks.pid").write_text(str(os.getpid()))
assert fctl._slow_pid(rd) is None, "a live pid that is not a slow run is not trusted"
(rd / "slow-checks.pid").unlink()
job = json.loads((root / "factory/board.json").read_text())["jobs"][0]
(rd / "slow-checks.md").write_text("SLOW: FAIL\n")
job["rounds"][0]["reviews"] = {"security": "PASS", "code": "CHANGES", "uiux": "n/a"}; save()
assert "checks: factory/jobs/001-x/rounds/1/slow-checks.md" in f("brief", "001-x", "builder")
(rd / "gate.md").write_text("GATE: FAIL\n")
assert "gate: factory/jobs/001-x/rounds/1/gate.md" in f("brief", "001-x", "builder")
assert "Protected paths (never modify or delete" in (jd / "context.md").read_text() and "tsconfig*.json" in (jd / "context.md").read_text()

job["rounds"] = [{"n": 1, "kind": "factory", "tree": t0, "reviews": {"security": "PASS", "code": "PASS", "uiux": "n/a"}}]
(rd / "gate.md").unlink(); (rd / "slow-checks.md").unlink()
r = nxt()
assert r["do"] == "run" and r["what"].startswith("lint, test, build once"), r
(rd / "gate.md").write_text("GATE: PASS\n"); (rd / "slow-checks.md").write_text("SLOW: ERROR\n")
assert nxt()["do"] == "ask"
print("ok")
