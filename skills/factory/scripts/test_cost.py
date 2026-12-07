#!/usr/bin/env python3
"""Cost features of `fctl.py next`: size gate, budget tiers, model by risk, security carry-forward, database reviewer, escalate hints.
Run: python3 test_cost.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-cost-"))
jd = root / "factory/jobs/001-x"
for n in (1, 2):
    (jd / f"rounds/{n}").mkdir(parents=True)
(root / "factory/project.md").write_text(
    "Has UI: no\nSlopcheck: no\nEscalate paths: src/routes/api/public/**, supabase/migrations/**\nCode navigation: trail (trail ask)\nJob budget: 15M\n")
(jd / "feature.md").write_text("f"); (jd / "baseline.md").write_text("")
job = {"id": "001-x", "stage": "spec", "ui": False, "start_tree": "T0", "rounds": [], "tokens": 0}


def save():
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))


def nxt(patches=True):
    if patches:
        for r_ in job["rounds"]:
            d_ = jd / "rounds" / str(r_["n"]); d_.mkdir(parents=True, exist_ok=True)
            for nm in ("diff.patch", "delta.patch"):
                if not (d_ / nm).exists(): (d_ / nm).write_text("")
            if "pending" in (r_.get("reviews") or {}).values() and not (d_ / "gate.md").exists():
                (d_ / "gate.md").write_text("GATE: PASS\n"); (d_ / "slow-checks.md").write_text("SLOW: PASS\n")
    save()
    p = subprocess.run([sys.executable, F, "next", "001-x"], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout)


def models(r):
    return {a["role"]: a["model"] for a in r["agents"]}


def diff(*paths):
    return "".join(f"diff --git a/{p} b/{p}\n" for p in paths)


# size gate: S asks once, then proceeds
(jd / "spec.v1.md").write_text("## Size\nS - 2 files\n## UI\nno\n")
r = nxt(); assert r["do"] == "ask" and "small" in r["why"], r
job["size_ok"] = True
(jd / "preflight.md").write_text("| AC1 | test | ready |\n")
assert nxt()["do"] == "run"

# budget tier: S caps the 15M project budget at 3M
job.update(stage="build", rounds=[{"n": 1, "kind": "factory", "tree": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}])
job["tokens"] = 3_100_000
r = nxt(); assert r["do"] == "ask" and "3000000" in r["why"], r
job["tokens"] = 2_600_000                                  # 87%: warn, still spawns
r = nxt(); assert r["do"] == "spawn" and "87%" in r["warn"], r
job["tokens"] = 0

# model by risk + nav line: S builds on sonnet, M on opus
r = nxt(); assert models(r) == {"builder": "sonnet"}, r
assert "nav: trail (trail ask)" in r["agents"][0]["prompt"]
(jd / "spec.v1.md").write_text("## Size\nM\n## UI\nno\n")
assert models(nxt()) == {"builder": "opus"}

# round 1 reviewed with PASS; round 2 delta touches only docs -> security carried, not re-run
(jd / "rounds/1/build.md").write_text("b"); (jd / "rounds/1/diff.patch").write_text(diff("docs/a.md", "src/lib/x.ts"))
(jd / "rounds/1/security.md").write_text("VERDICT: PASS\nFalse alarms: 0\n")
job["rounds"] = [
    {"n": 1, "kind": "factory", "tree": "T1", "reviews": {"security": "PASS", "code": "CHANGES", "uiux": "n/a"}},
    {"n": 2, "kind": "factory", "tree": "T2", "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]
(jd / "rounds/2/build.md").write_text("b"); (jd / "rounds/2/diff.patch").write_text(diff("docs/a.md", "src/lib/x.ts"))
(jd / "rounds/2/delta.patch").write_text(diff("src/lib/auth.ts"))
r = nxt(); assert r["do"] == "spawn" and [a["role"] for a in r["agents"]][0] == "security", r   # security-relevant source is never skipped
(jd / "rounds/2/delta.patch").write_text(diff("docs/a.md", "tests/unit/x.test.ts"))
r = nxt(); assert r["do"] == "run" and r["cmd"] == "carry 001-x security", r                   # only docs and tests: carried
save()
assert subprocess.run([sys.executable, F, "carry", "001-x", "security"], cwd=root, capture_output=True, text=True).returncode == 0
assert "Carried from round 1" in (jd / "rounds/2/security.md").read_text()
job = json.loads((root / "factory/board.json").read_text())["jobs"][0]
assert job["rounds"][1]["reviews"]["security"] == "PASS"
r = nxt(); assert r["do"] == "spawn" and [a["role"] for a in r["agents"]] == ["code"], r      # uiux has no UI: auto-pass rides in `then`

# a delta that touches an auth/endpoint path is never carried; a migration also adds the database reviewer
job["rounds"][1]["reviews"] = {"security": "pending", "code": "pending", "uiux": "n/a"}
(jd / "rounds/2/delta.patch").write_text(diff("src/routes/api/public/hook.ts", "supabase/migrations/20261021_x.sql"))
(jd / "rounds/2/diff.patch").write_text(diff("src/routes/api/public/hook.ts", "supabase/migrations/20261021_x.sql"))
r = nxt(); assert r["do"] == "spawn", r
assert [a["role"] for a in r["agents"]] == ["security", "code", "database"], r
assert models(r)["security"] == "opus" and models(r)["database"] == "opus" and models(r)["code"] == "sonnet", models(r)

# approver prompt lists the escalate-path hits and runs on opus only then
job["rounds"][1]["reviews"] = {"security": "PASS", "code": "PASS", "uiux": "n/a", "database": "PASS"}
(jd / "rounds/2/checks.md").write_text("ok")
r = nxt(); assert r["do"] == "spawn" and r["agents"][0]["role"] == "approver", r
assert "escalate: src/routes/api/public/hook.ts, supabase/migrations/20261021_x.sql" in r["agents"][0]["prompt"], r
assert r["agents"][0]["model"] == "opus"
(jd / "rounds/2/diff.patch").write_text(diff("src/lib/x.ts"))
r = nxt(); assert "escalate:" not in r["agents"][0]["prompt"] and r["agents"][0]["model"] == "sonnet", r

# project.md override wins
(root / "factory/project.md").write_text((root / "factory/project.md").read_text() + "Models: approver=opus\n")
assert nxt()["agents"][0]["model"] == "opus"
# carry of a carry does not stack banners
job["rounds"].append({"n": 3, "kind": "factory", "tree": "T3", "reviews": {"security": "pending", "code": "pending", "uiux": "n/a"}})
job["rounds"][1]["reviews"] = {"security": "PASS", "code": "CHANGES", "uiux": "n/a"}
(jd / "rounds/3").mkdir(exist_ok=True); (jd / "rounds/3/build.md").write_text("b"); (jd / "rounds/3/delta.patch").write_text(diff("README.md"))
(jd / "rounds/3/diff.patch").write_text(diff("README.md"))
save()
assert subprocess.run([sys.executable, F, "carry", "001-x", "security"], cwd=root, capture_output=True, text=True).returncode == 0
assert (jd / "rounds/3/security.md").read_text().count("Carried from round") == 1

# a database CHANGES is rechecked even when the fix round does not touch SQL
job = json.loads((root / "factory/board.json").read_text())["jobs"][0]
job["rounds"] = [
    {"n": 1, "kind": "factory", "tree": "T1", "reviews": {"security": "PASS", "code": "PASS", "uiux": "n/a", "database": "CHANGES"}},
    {"n": 2, "kind": "factory", "tree": "T2", "reviews": {"security": "pending", "code": "pending", "uiux": "n/a"}}]
(jd / "rounds/2/delta.patch").write_text(diff("src/lib/x.ts")); (jd / "rounds/2/diff.patch").write_text(diff("src/lib/x.ts"))
r = nxt(); assert r["do"] == "spawn" and "database" in [a["role"] for a in r["agents"]], r

# the untouched spec template "S | M | L" is not a size
(jd / "spec.v1.md").write_text("## Size\nS | M | L\n")
job["rounds"] = []; job.update(stage="spec", size_ok=False)
r = nxt(); assert r["do"] != "ask" or "small" not in r["why"], r
print("ok")
