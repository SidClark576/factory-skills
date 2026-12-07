#!/usr/bin/env python3
"""Audit batches A (gate holes) and B (loop attempts). Each assert is a case the 2026-11-24 audit reproduced. Run: python3 test_abc.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
F = str(HERE / "fctl.py")
sys.path.insert(0, str(HERE))
import fctl  # noqa: E402

# CODE-4: the security lens sees actions, admin, trpc, graphql, resolvers, supabase and env files
for p in ("app/actions/delete-user.ts", "lib/admin.ts", "lib/supabase/admin.ts", "server/trpc/users.ts",
          "src/graphql/resolvers.ts", "src/lib/env.ts", "app/actions.ts", "app/_actions/delete-user.ts", "lib/userActions.ts"):
    assert fctl._SEC_LENS.search(p), p
for p in ("src/components/Button.tsx", "README.md", "src/lib/format.ts"):
    assert not fctl._SEC_LENS.search(p), p

# CODE-3: a security PASS is carried only over inert paths (not scripts, env files or manifests under tests/ docs/)
for p in ("README.md", "docs/guide.md", "tests/a.test.ts", "src/a.snap", "public/x.png"):
    assert fctl._inert(p), p
for p in ("requirements.txt", "docs/deploy.sh", "tests/fixtures/.env", "docs/ci.yml", "tests/seed.sql", "package.json"):
    assert not fctl._inert(p), p

# CODE-5: a root package.json edit is not hidden by a listed packages/web/package.json
assert not fctl._listed("package.json", "- packages/web/package.json: bump")
assert fctl._listed("package.json", "- package.json: bump")
assert fctl._listed("src/a.ts", "- `src/a.ts`: x, and (src/a.ts.) again") and fctl._listed("src/a.ts", "src/a.ts.") and fctl._listed("src/a.ts", "- ./src/a.ts: x")
assert not fctl._listed("src/a.ts", "- src/a.tsx: x") and not fctl._listed("a.ts", "- src/a.ts")

# CODE-6: bold NOT READY is NOT READY
for l in ("| AC1 | **NOT READY** | no db |", "| AC1 | NOT READY | x |", "AC1: **NOT READY** no login", "| AC1 | __not ready__ |"):
    assert fctl._not_ready(l), l
assert not fctl._not_ready("| AC1 | ready | browser |")

# CODE-2 and Ownership: the fast lane needs clean checks and is never taken by an ownership job
root = Path(tempfile.mkdtemp(prefix="factory-abc-"))
os.chdir(root)
(root / "factory").mkdir()
(root / "factory/project.md").write_text("Autopilot: yes\n")
jd = root / "factory/jobs/001-x"; rd = jd / "rounds/1"; rd.mkdir(parents=True)
(rd / "diff.patch").write_text("diff --git a/src/Button.test.tsx b/src/Button.test.tsx\n")
(jd / "feature.md").write_text("# x\n")
job = {"id": "001-x", "human_checks": []}
for good in ("Tests: 40 passed\nlint ok\n", "40 passed, 0 failures", "tsc: Found 0 errors\n40 passed", "Errors: 0\n40 passed", "no errors; 40 passed"):
    (rd / "checks.md").write_text(good); assert fctl._low_risk(job, jd, rd), good
for bad in ("Tests: 40 passed, 2 failures\n", "2 failed, 38 passed", "Errors: 1\n 40 passed", "40 passed, failing lint", "Found 3 errors\n40 passed", "1 failure and 0 failures\n40 passed"):
    (rd / "checks.md").write_text(bad); assert not fctl._low_risk(job, jd, rd), bad
(rd / "checks.md").write_text("Tests: 40 passed\n")
(jd / "feature.md").write_text("# x\n\nOwnership: yes\n")
assert fctl._ownership(jd) and not fctl._low_risk(job, jd, rd)
(jd / "feature.md").write_text("# x\n\n- **Ownership:** yes\n"); assert fctl._ownership(jd)
(jd / "feature.md").write_text("# x\nOwnership: no\n"); assert not fctl._ownership(jd)

# UI delta: styles, astro and tailwind config count as UI
sd = Path(tempfile.mkdtemp(prefix="factory-ui-")); (sd / "factory").mkdir(); (sd / "factory/project.md").write_text("Has UI: yes\n")
os.chdir(sd)
for p, want in (("src/a.scss", True), ("src/Page.astro", True), ("tailwind.config.ts", True), ("src/a.tsx", True), ("src/api.ts", False), ("README.md", False)):
    (sd / "d").mkdir(exist_ok=True); (sd / "d/delta.patch").write_text(f"diff --git a/{p} b/{p}\n")
    assert fctl._ui_in_delta(sd / "d") is want, p
os.chdir(root)

# B: `attempt` counts a builder that wrote nothing; `next` escalates at two
r = Path(tempfile.mkdtemp(prefix="factory-abc2-")); (r / "factory/jobs/001-x/rounds/1").mkdir(parents=True)
(r / "factory/project.md").write_text("Base branch: development\nHas UI: no\nSlopcheck: no\n")
for c in (["init", "-q", "-b", "feat/x"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
    subprocess.run(["git", *c], cwd=r, check=True, capture_output=True)
(r / "factory/jobs/001-x/feature.md").write_text("# x\n"); (r / "factory/jobs/001-x/spec.v1.md").write_text("# s\n"); (r / "factory/jobs/001-x/baseline.md").write_text("")
job = {"id": "001-x", "stage": "build", "branch": "feat/x", "ui": False, "start_tree": "T0", "reviewed_tree": "T0",
       "rounds": [{"n": 1, "kind": "factory", "tree": None, "reviews": {}}]}
(r / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
env = {**os.environ, "HOME": tempfile.mkdtemp(prefix="factory-abc-home-")}


def f(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=r, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout.strip()


def board():
    return json.loads((r / "factory/board.json").read_text())["jobs"][0]


assert json.loads(f("next", "001-x")[1])["do"] == "spawn"
rc, out = f("attempt", "001-x", "builder"); assert rc == 0 and json.loads(out) == {"role": "builder", "no_output": True}, out
assert board()["attempts"]["builder-1"] == 1 and json.loads(f("next", "001-x")[1])["do"] == "spawn"   # one miss: try again
f("attempt", "001-x", "builder")
x = json.loads(f("next", "001-x")[1]); assert x["do"] == "escalate" and "builder returned no output twice" in x["reason"], x
(r / "factory/jobs/001-x/rounds/1/build.md").write_text("done\n")                                   # output exists: no count
rc, out = f("attempt", "001-x", "builder"); assert json.loads(out)["no_output"] is False and board()["attempts"]["builder-1"] == 2
assert f("attempt", "001-x", "code")[0] == 2 and f("attempt", "999-x", "builder")[0] == 2           # only the three roles; unknown job
# spec-writer: a revision counts as no output until it is newer than feature.md
import time
fj = r / "factory/jobs/001-x"; (fj / "feature.md").write_text("# x\n"); time.sleep(0.05); (fj / "spec.v1.md").write_text("# s\n")
assert json.loads(f("attempt", "001-x", "spec-writer")[1])["no_output"] is False
time.sleep(0.05); (fj / "feature.md").write_text("# x\nanswers\n")
assert json.loads(f("attempt", "001-x", "spec-writer")[1])["no_output"] is True and board()["attempts"]["spec-writer-1"] == 1
print("test_abc ok")
