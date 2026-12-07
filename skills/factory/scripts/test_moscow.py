#!/usr/bin/env python3
"""MoSCoW backlog lines: `- [ ] (S) <phase> (from <id>)` and `(C)` work in every backlog reader (the chain in `F next`,
`F health --json` that autoresume reminds from, `F archive`), a line without a tag still works, and a job's `chain_line`
owns its line whether it was recorded with the tag or without it. Run: python3 test_moscow.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-moscow-")).resolve()
subprocess.run(["git", "init", "-q"], cwd=root, check=True)
(root / "factory/jobs/001-x").mkdir(parents=True)
(root / "factory/project.md").write_text("Has UI: no\nSlopcheck: no\nAutopilot: yes\n")
fake = root / "bin"; fake.mkdir()
(fake / "gh").write_text("#!/bin/sh\necho MERGED\n"); (fake / "gh").chmod(0o755)
ENV = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"}
JOB = {"id": "001-x", "stage": "shipped", "autoship_tried": True, "ship": {"pr_url": "https://github.com/o/r/pull/7"},
       "updated": "2026-01-01T00:00:00Z", "stage_log": [{"stage": "shipped", "at": "2026-01-01T00:00:00Z"}]}


def run(*args, backlog, chain_line=None):
    (root / "factory/backlog.md").write_text("# Backlog\n" + backlog)
    jobs = [JOB] + ([{"id": "002-x", "stage": "shipped", "chain_root": "001-x", "chain_line": chain_line}] if chain_line else [])
    (root / "factory/board.json").write_text(json.dumps({"jobs": jobs}))
    (root / "factory/board.archive.json").unlink(missing_ok=True)
    p = subprocess.run([sys.executable, F, *args], cwd=root, capture_output=True, text=True, env=ENV)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout


def phase(backlog, chain_line=None):
    r = json.loads(run("next", "001-x", backlog=backlog, chain_line=chain_line))
    acts = [x["act"] for x in json.loads(run("health", "--json", backlog=backlog, chain_line=chain_line))["stuck"]]
    if r["do"] == "done":
        assert acts == [], acts
        return None
    line = r["what"].split("Next phase ready: /factory ")[1].split('"')[0]
    assert acts == [f"/factory {line}"], (acts, line)
    return line


TAGGED = "- [x] (S) Phase 1 (001-x)\n- [ ] Other (from 000-y)\n- [ ] (S) Phase 2: totals (from 001-x)\n- [ ] (C) Phase 3: export (from 001-x)\n"
assert phase(TAGGED) == "(S) Phase 2: totals (from 001-x)"
assert phase(TAGGED, chain_line="(S) Phase 2: totals (from 001-x)") == "(C) Phase 3: export (from 001-x)"
assert phase(TAGGED, chain_line="Phase 2: totals (from 001-x)") == "(C) Phase 3: export (from 001-x)"
assert phase(TAGGED, chain_line="(C) Phase 3: export (from 001-x)") == "(S) Phase 2: totals (from 001-x)"
UNTAGGED = "- [ ] Phase 2: totals (from 001-x)\n- [ ] Phase 3: export (from 001-x)\n"
assert phase(UNTAGGED) == "Phase 2: totals (from 001-x)"
assert phase(UNTAGGED, chain_line="Phase 2: totals (from 001-x)") == "Phase 3: export (from 001-x)"
assert phase("- [ ] (C) Phase 2: totals (from 001-x)\n", chain_line="(C) Phase 2: totals (from 001-x)") is None

for chain_line, kept in ((None, True), ("Phase 2: totals (from 001-x)", False)):
    out = run("archive", "--older", "0", "--media-older", "0", backlog="- [ ] (S) Phase 2: totals (from 001-x)\n", chain_line=chain_line)
    live = [j["id"] for j in json.loads((root / "factory/board.json").read_text())["jobs"]]
    assert ("001-x" in live) == kept, (chain_line, live, out)
print("ok")
