#!/usr/bin/env python3
"""mdfmt: blank lines around headings, lists, tables and fences; idempotent; fences untouched; `next` asks for fmt once. Run: python3 test_fmt.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import fctl

src = "# T\n## Result\nline\n## Done\n- a\n- b\n## Steps\n1. open\n   more\n2. click\nExpected: ok\nDo not tick if bad\n## T\n| a | b |\n|---|---|\n```\n# not a heading\n- not a list\n```\nend  \n\n\n\ntail\n"
want = "# T\n\n## Result\n\nline\n\n## Done\n\n- a\n- b\n\n## Steps\n\n1. open\n   more\n2. click\n\nExpected: ok\n\nDo not tick if bad\n\n## T\n\n| a | b |\n|---|---|\n\n```\n# not a heading\n- not a list\n```\n\nend\n\ntail\n"
got = fctl.mdfmt(src)
assert got == want, got
assert fctl.mdfmt(got) == got, "not idempotent"
assert fctl.mdfmt(want) == want
# a well-formed spec is left alone, including nested bullets and a wrapped item
ok = "# S\n\n## Goal\n\ntext\n\n- [ ] AC1 x\n  - nested\n- [ ] AC2 y\n"
assert fctl.mdfmt(ok) == ok
print("test_fmt ok")

# `handchecks` formats the job's files before linting; `fmt` is idempotent
import json, os, subprocess, tempfile
root = Path(tempfile.mkdtemp(prefix="factory-fmt-")); jd = root / "factory/jobs/001-x"; jd.mkdir(parents=True)
subprocess.run(["git", "init", "-q", "-b", "development"], cwd=root, check=True)
(root / "factory/board.json").write_text(json.dumps({"jobs": [{"id": "001-x", "stage": "report", "human_checks": [], "handchecks_v": 2}]}))
(jd / "report.md").write_text("# r\n## Result\nok\n")
def F(*a): return subprocess.run([sys.executable, str(Path(fctl.__file__)), *a], cwd=root, capture_output=True, text=True, env={**os.environ, "HOME": str(root)})
F("handchecks", "001-x")
assert (jd / "report.md").read_text() == "# r\n\n## Result\n\nok\n", (jd / "report.md").read_text()
assert json.loads(F("fmt", "001-x").stdout) == {"formatted": 0}
print("test_fmt handchecks ok")
