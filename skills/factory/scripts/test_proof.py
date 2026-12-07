#!/usr/bin/env python3
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
F = str(HERE / "fctl.py")
sys.path.insert(0, str(HERE))
import fctl

root = Path(tempfile.mkdtemp(prefix="factory-proof-")).resolve()
jd = root / "factory/jobs/001-x"
(jd / "rounds/1").mkdir(parents=True)
(root / "factory/project.md").write_text("Autopilot: yes\nHas UI: no\nSlopcheck: no\n")
job = {"id": "001-x", "stage": "build", "ui": False, "start_tree": "T0", "reviewed_tree": "T0", "human_checks": [],
       "rounds": [{"n": 1, "kind": "factory", "tree": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]}


def run(*a):
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
    p = subprocess.run([sys.executable, F, *a], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout) if a[0] == "next" else p.stdout


r = run("next", "001-x")
assert r["do"] == "run" and "baseline.md" in r["what"], r
(jd / "baseline.md").write_text("lint: PASS\n")
r = run("next", "001-x")
assert r["do"] == "spawn" and r["agents"][0]["role"] == "builder", r

assert f"repo: {root}\n" in run("brief", "001-x", "code") + "\n"
job["worktree"] = {"slug": "cetus", "path": "/w/cetus"}
for role in ("builder", "code", "approver"):
    assert "repo: /w/cetus" in run("brief", "001-x", role), role

assert "human:" not in run("brief", "001-x", "builder")
job["rounds"].append({"n": 2, "kind": "human", "tree": None, "reviews": {"code": "pending"}})
(jd / "rounds/2").mkdir()
(jd / "rounds/2/human.md").write_text("say Clients, not Your team\n")
assert "human: factory/jobs/001-x/rounds/2/human.md" in run("brief", "001-x", "builder")
assert "human: first" in fctl.RESUME_NOTE["builder"]

job["stage"] = "approve"
r = run("next", "001-x")
assert r["do"] == "spawn" and "warn" not in r and "retry:" not in r["agents"][0]["prompt"], r
job["attempts"] = {"approver-2": 1}
r = run("next", "001-x")
assert r["do"] == "spawn" and "decision.md" in r["warn"], r
assert "retry: " in r["agents"][0]["prompt"] and "Write factory/jobs/001-x/decision.md first" in r["agents"][0]["prompt"], r
job["attempts"] = {"approver-2": 2}
assert run("next", "001-x")["do"] == "escalate"

os.chdir(root)
rd = jd / "rounds/1"
(rd / "diff.patch").write_text("diff --git a/PRD.md b/PRD.md\n")
(rd / "checks.md").write_text("Tests: 40 passed\n")
(jd / "feature.md").write_text("# x\nLane: fast\n\n## Decisions\n- PRD.md only.\n")
j4 = {"id": "001-x", "human_checks": []}
assert fctl._low_risk(j4, jd, rd)
(jd / "feature.md").write_text("# x\nLane: fast\n\n## MoSCoW (Decided by Claude (autopilot))\n- Must: PRD.md\n")
assert fctl._low_risk(j4, jd, rd)
(jd / "feature.md").write_text("# x\nLane: fast\n\n## Decisions\n- No grill-me: owner away (Decided by Claude (autopilot)).\n")
assert not fctl._low_risk(j4, jd, rd)

g = Path(tempfile.mkdtemp(prefix="factory-links-")).resolve()
subprocess.run(["git", "init", "-q"], cwd=g, check=True)
(g / ".gitignore").write_text(".wolf/\n.claude/*\n")
(g / ".trail").mkdir(); (g / ".trail/.gitignore").write_text("cache/\n")
(g / ".claude").mkdir(); (g / "docs").mkdir()
(g / "AGENTS.md").write_text("Read `.wolf/anatomy.md`, `.trail/cache/INDEX.md`, `.claude/rules/openwolf.md` and `docs/gone.md`.\n")
want = [("AGENTS.md", "docs/gone.md")]
assert fctl._docs_links(g) == want, fctl._docs_links(g)
(g / ".wolf").mkdir()
assert fctl._docs_links(g) == want, fctl._docs_links(g)
shutil.rmtree(g); shutil.rmtree(root)
print("ok")
