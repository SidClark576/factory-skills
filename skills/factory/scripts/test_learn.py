#!/usr/bin/env python3
"""learn.py picks only review/human/build/decision/escaped/feature/spec files newer than the last run. Run: python3 test_learn.py"""
import os, tempfile, time
from pathlib import Path
import learn as L

repo = Path(tempfile.mkdtemp(prefix="factory-learn-"))
rd = repo / "factory/jobs/001-x/rounds/1"; rd.mkdir(parents=True)
for n in ("code.md", "human.md", "build-A.md", "children.md", "notes.txt", "spec-notes.md"):
    (rd / n).write_text("x")
(repo / "factory/jobs/001-x/decision.round1.md").write_text("x")
(repo / "factory/escaped.md").write_text("x")
for n in ("feature.md", "spec.v2.md", "baseline.md"):
    (repo / "factory/jobs/001-x" / n).write_text("x")
old = rd / "uiux.md"; old.write_text("x"); os.utime(old, (time.time() - 7200,) * 2)
L.repos = lambda: [repo]
got = sorted(p.name for p in L.changed(time.time() - 3600)[repo])
assert got == ["code.md", "decision.round1.md", "escaped.md", "feature.md", "human.md", "spec.v2.md"], got
assert L.changed(time.time() + 60) == {}                      # nothing newer: no model call
assert "- Type: check or prose" in L.PROMPT.format(agents="a", date="d", files="f", earlier="e")  # braces still format
print("ok")
