#!/usr/bin/env python3
"""Security reviewer runs only when the delta touches a security-relevant path.
Run: python3 test_scope.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))


def setup(delta_paths, project="Has UI: yes; src/**\nSlopcheck: no\n"):
    root = Path(tempfile.mkdtemp(prefix="factory-scope-"))
    jd = root / "factory/jobs/001-x"
    rd = jd / "rounds/1"
    rd.mkdir(parents=True)
    (root / "factory/project.md").write_text(project)
    for f in ("feature.md", "baseline.md", "spec.v1.md", "preflight.md"):
        (jd / f).write_text("AC1: ready\n" if f == "preflight.md" else "x")
    (rd / "build.md").write_text("b")
    (rd / "gate.md").write_text("GATE: PASS\n"); (rd / "slow-checks.md").write_text("SLOW: PASS\n")
    patch = "".join(f"diff --git a/{p} b/{p}\n" for p in delta_paths)
    (rd / "diff.patch").write_text(patch)
    (rd / "delta.patch").write_text(patch)
    job = {"id": "001-x", "stage": "review", "ui": False, "start_tree": "T0", "reviewed_tree": "T0", "checkpoint": True,
           "rounds": [{"n": 1, "kind": "factory", "tree": "T1", "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]}
    (root / "factory/board.json").write_text(json.dumps({"jobs": [job]}))
    return root


def run(root, *args, env=None):
    p = subprocess.run([sys.executable, F, *args], cwd=root, capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout


def roles(root):
    r = json.loads(run(root, "next", "001-x"))
    assert r["do"] == "spawn", r
    return [a["role"] for a in r["agents"]], r


# plain UI code: security is not spawned, it is autopassed by review-done
got, r = roles(setup(["src/components/Card.tsx"]))
assert "security" not in got and "code" in got, r
assert "autopasses" in r["then"][0] and "security" in r["then"][0], r

# built-in security lens: auth path -> security runs
got, _ = roles(setup(["src/auth/session.ts"]))
assert "security" in got, got

# project.md hotspot word -> security runs
got, _ = roles(setup(["src/billing/invoice.ts"], "Has UI: no\nSecurity hotspots: auth, billing, public endpoints\n"))
assert "security" in got, got

# escalate path glob -> security runs
got, _ = roles(setup(["lambda/Proxy.py"], "Has UI: no\nEscalate paths: lambda/**\n"))
assert "security" in got, got

# dependency manifest (built-in sensitive list) -> security runs
got, _ = roles(setup(["package.json"]))
assert "security" in got, got

# hotspots written as a prose block with bullets, backticks, a trailing slash and a glob (styles seen in real project.md files)
BLOCK = """Has UI: no
- **Security hotspots**:
  - Auth + RBAC: `src/proxy.ts`, `lib/role/rbac.ts`, `lib/auth/`. Never trust the client or the request body.
  - Links go through `sanitizeInternalLink()` (`lib/linkcheck.ts`); routes under app/(staff)/**, `next.config.*`
Escalate paths: none
"""
for p in ("lib/auth/x.ts", "lib/linkcheck.ts", "app/(staff)/page.tsx", "lib/role/rbac.ts"):
    got, _ = roles(setup([p], BLOCK))
    assert "security" in got, (p, got)
got, _ = roles(setup(["src/components/Card.tsx"], BLOCK))  # prose words ("client", "request") don't match every path
assert "security" not in got, got

# the widened built-in lens (files the review found slipping through)
for p in ("lib/requestSecurity.ts", "lib/rateLimit.ts", "lib/safeLink.ts", "supabase/functions/x/index.ts",
          "next.config.js", "vercel.json", "lib/crypto.ts", "src/jwt.ts", "lib/cookies.ts", "infra/main.tf", "src/proxy.ts"):
    got, _ = roles(setup([p]))
    assert "security" in got, (p, got)

# empty delta: we can't tell what changed, so security runs
got, _ = roles(setup([]))
assert "security" in got, got

# round 2 after security asked for changes: the fix must be re-reviewed even if it only touches UI code
root = setup(["src/components/Card.tsx"])
b = json.loads((root / "factory/board.json").read_text())
b["jobs"][0]["rounds"] = [
    {"n": 1, "kind": "factory", "tree": "T1", "reviews": {"security": "CHANGES", "code": "PASS", "uiux": "n/a"}},
    {"n": 2, "kind": "factory", "tree": "T2", "reviews": {"security": "pending", "code": "pending", "uiux": "pending"}}]
(root / "factory/board.json").write_text(json.dumps(b))
r2 = root / "factory/jobs/001-x/rounds/2"
r2.mkdir()
(r2 / "gate.md").write_text("GATE: PASS\n"); (r2 / "slow-checks.md").write_text("SLOW: PASS\n")
for f in ("build.md", "diff.patch", "delta.patch"):
    (r2 / f).write_text("diff --git a/src/components/Card.tsx b/src/components/Card.tsx\n" if f != "build.md" else "b")
got, _ = roles(root)
assert "security" in got, got

# review-done writes the security n/a when nothing security-relevant changed
root = setup(["src/components/Card.tsx"])
(root / "factory/jobs/001-x/rounds/1/code.md").write_text("VERDICT: PASS\nFalse alarms: 0\n")
out = json.loads(run(root, "review-done", "001-x"))
assert out["verdicts"].get("security") == "n/a", out
sec = (root / "factory/jobs/001-x/rounds/1/security.md").read_text()
assert sec.startswith("VERDICT: PASS") and "security-relevant" in sec, sec

print("test_scope: ok")
