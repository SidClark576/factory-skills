#!/usr/bin/env python3
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
SKILL = Path(F).resolve().parent.parent
REFS = SKILL / "references"
STAGES = ["guard", "intake", "spec", "preflight", "build", "gate", "checkpoint", "review", "approve", "report"]
COMMANDS = ["next", "rework", "finish", "ship", "approve", "handchecks", "resume", "cancel", "review", "audit", "wt", "run",
            "archive", "dashboard", "gates", "escaped", "init"]

for folder, names in (("stages", STAGES), ("commands", COMMANDS)):
    files = sorted(p.stem for p in (REFS / folder).glob("*.md"))
    assert files == sorted(names), (folder, files)
    index = (REFS / f"{folder}.md").read_text()
    assert set(re.findall(rf"`{folder}/([\w-]+)\.md`", index)) == set(names), folder
    assert len(index) < 2000, f"{folder}.md is an index, not the old file"

home = Path.home() / ".claude"
sources = [SKILL / "SKILL.md", SKILL / "agent-rules.md", SKILL / "dashboard.html", SKILL / "scripts/fctl.py",
           *SKILL.glob("references/**/*.md"), *SKILL.glob("workflows/*.js"), *home.glob("agents/factory-*.md"), *SKILL.glob("agents/factory-*.md"),
           home / "skills/app-build-starter/SKILL.md", Path.home() / ".agents/skills/factory/SKILL.md"]
for src in sources:
    if not src.exists():
        continue
    text = src.read_text(errors="replace")
    for folder, name in re.findall(r"\b(stages|commands)/([\w-]+)\.md", text):
        assert (REFS / folder / f"{name}.md").exists(), (str(src), f"{folder}/{name}.md")
    if src.parent != REFS:
        assert not re.search(r"\b(stages|commands)\.md\b", text), (str(src), "points at an old whole file")
for name in re.findall(r'say\("\w+", "([\w/]+\.md)"', (SKILL / "scripts/fctl.py").read_text()):
    assert (REFS / name).exists(), name

root = Path(tempfile.mkdtemp(prefix="factory-icm-"))
jd = root / "factory/jobs/001-x"
(jd / "rounds/1").mkdir(parents=True)
(root / "factory/project.md").write_text("Has UI: yes; src/**\nSlopcheck: no\nAuth for local checks: hosted\nTest login: none\n")
job = {"id": "001-x", "stage": "intake", "ui": True, "start_tree": None, "dev_server": {"port": 5180}, "rounds": [], "reason": ""}


def nxt():
    for r_ in job["rounds"]:
        d_ = jd / "rounds" / str(r_["n"]); d_.mkdir(parents=True, exist_ok=True)
        for nm in ("diff.patch", "delta.patch"):
            if not (d_ / nm).exists(): (d_ / nm).write_text("")
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
    p = subprocess.run([sys.executable, F, "next", "001-x"], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout)


def expect(do, read):
    res = nxt()
    assert res["do"] == do, (do, res)
    got = res.get("read")
    if read is None:
        assert got is None, (do, res)
    else:
        assert got == str(REFS / read) and Path(got).exists(), (read, res)
    return res


expect("ask", "stages/intake.md")
(jd / "feature.md").write_text("f")
expect("run", "stages/intake.md")
job["start_tree"] = job["reviewed_tree"] = "T0"; (jd / "baseline.md").write_text("")
expect("spawn", "stages/spec.md")
job["stage"] = "spec"
expect("spawn", "stages/spec.md")
job["stage"] = "spec"
(jd / "spec.v1.md").write_text("## Open questions\n- which?\n")
os.utime(jd / "feature.md", (0, 0))
expect("ask", "stages/spec.md")
(jd / "spec.v1.md").write_text("## Options\n- a\n- b\n")
expect("ask", "stages/spec.md")
(jd / "feature.md").write_text("f\n## Chosen option\na\n")
(jd / "spec.v1.md").write_text("## Size\nM\n")
expect("run", "stages/preflight.md")
(jd / "preflight.md").write_text("AC1 browser: NOT READY (hosted auth)\n")
expect("ask", "stages/preflight.md")
(jd / "preflight.md").write_text("AC1 browser: ready\n")
assert "cmd" in expect("run", None)
job["stage"] = "build"
job["rounds"] = [{"n": 1, "kind": "factory", "tree": None, "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]
expect("spawn", "stages/build.md")
(jd / "rounds/1/build.md").write_text("b")
expect("run", "stages/build.md")
job["rounds"][0]["tree"] = "T1"
(jd / "rounds/1/gate.md").write_text("GATE: FAIL\n## Protected paths and tests\n- BLOCKING: modified: tsconfig.json\n")
expect("ask", "stages/gate.md")
(jd / "rounds/1/gate.md").write_text("GATE: PASS\n")
(jd / "rounds/1/slow-checks.md").write_text("SLOW: PASS\n")
expect("run", "stages/checkpoint.md")
job["checkpoint"] = True
(jd / "rounds/1/delta.patch").write_text("diff --git a/src/api/a.tsx b/src/api/a.tsx\n")
expect("spawn", "stages/review.md")
job["rounds"][0]["reviews"] = {"security": "PASS", "code": "CHANGES", "uiux": "PASS"}
for n in (2, 3):
    job["rounds"].append({"n": n, "kind": "factory", "tree": f"T{n}", "reviews": {"security": "PASS", "code": "CHANGES", "uiux": "n/a"}})
    (jd / f"rounds/{n}").mkdir(exist_ok=True); (jd / f"rounds/{n}/build.md").write_text("b")
    (jd / f"rounds/{n}/gate.md").write_text("GATE: PASS\n"); (jd / f"rounds/{n}/slow-checks.md").write_text("SLOW: PASS\n")
expect("escalate", "stages/report.md")
job["stage"] = "approve"
(jd / "decision.md").write_text("APPROVE\n")
expect("report", "stages/report.md")
job["stage"] = "needs-human"
(jd / "handchecks.md").write_text("## Verified by Claude\n- x\n")
res = nxt()
assert res["do"] in ("ask", "run"), res
if res["do"] == "ask":
    assert "read" not in res, res
else:
    assert res["read"] == str(REFS / "stages/report.md"), res

sys.path.insert(0, str(Path(F).parent)); import fctl
g = Path(tempfile.mkdtemp(prefix="factory-icm-gate-")).resolve()
ENV = {**os.environ, "HOME": str(g / "home")}


def sh(*a):
    return subprocess.run(a, cwd=g, capture_output=True, text=True, check=True).stdout.strip()


def fj(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=g, capture_output=True, text=True, env=ENV)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(p.stdout)


(g / "docs").mkdir(); (g / "docs/a.md").write_text("a\n"); (g / "src").mkdir(); (g / "src/x.ts").write_text("x\n")
(g / "AGENTS.md").write_text("See [a](docs/a.md#top), [web](https://x.io), [anchor](#here), `src/x.ts`, `useX.ts`, `src/route`, `api/route`,\n"
                             "`supabase/migrations/YYYYMMDD_x.sql`, [gone](docs/gone.md) and `src/missing.ts`.\n"
                             "```\n[in code](docs/code-only.md)\n```\n")
(g / "CLAUDE.md").write_text("@AGENTS.md\n@MISSING.md\n")
(g / "ARCHITECTURE-ESSENTIALS.md").write_text("[ok](./docs/a.md) [up](../nowhere.md)\n")
(g / ".gitignore").write_text("/factory/\n")
(g / "factory").mkdir(); (g / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\nCheck command: none\n")
assert fctl._docs_links(g) == [("AGENTS.md", "docs/gone.md"), ("AGENTS.md", "src/missing.ts"), ("CLAUDE.md", "MISSING.md"),
                               ("ARCHITECTURE-ESSENTIALS.md", "../nowhere.md")], fctl._docs_links(g)
sh("git", "init", "-q", "-b", "feat/x"); sh("git", "config", "user.email", "t@t"); sh("git", "config", "user.name", "t")
sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
gj = g / "factory/jobs/001-x"; (gj / "rounds/1").mkdir(parents=True); (gj / "baseline.md").write_text("")
t0 = subprocess.run([sys.executable, F, "snapshot"], cwd=g, capture_output=True, text=True, env=ENV).stdout.strip()
gjob = {"id": "001-x", "branch": "feat/x", "stage": "build", "start_tree": t0, "reviewed_tree": t0,
        "rounds": [{"n": 1, "kind": "factory", "tree": t0, "reviews": {"code": "pending"}}]}
(g / "factory/board.json").write_text(json.dumps({"jobs": [gjob]}))
out = fj("gate", "001-x"); md = (gj / "rounds/1/gate.md").read_text()
assert out["gate"] == "PASS" and out["docs_links"] == 4, out
assert md.startswith("GATE: PASS") and "## Docs links" in md and "- WARN: AGENTS.md: docs/gone.md (no such file)" in md and "BLOCKING" not in md, md
(g / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\nCheck command: none\nDocs links: block\n")
out = fj("gate", "001-x"); md = (gj / "rounds/1/gate.md").read_text()
assert out["gate"] == "FAIL" and md.startswith("GATE: FAIL") and "- FAIL (Docs links: block): CLAUDE.md: MISSING.md" in md, md
(g / "docs/gone.md").write_text("x\n"); (g / "src/missing.ts").write_text("x\n"); (g / "MISSING.md").write_text("x\n")
(g / "ARCHITECTURE-ESSENTIALS.md").write_text("[ok](./docs/a.md)\n")
out = fj("gate", "001-x")
assert out["gate"] == "PASS" and out["docs_links"] == 0 and "Docs links" not in (gj / "rounds/1/gate.md").read_text(), out
print("ok")
