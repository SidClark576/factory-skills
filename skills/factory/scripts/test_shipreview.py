#!/usr/bin/env python3
import json, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))


def case(field, reviews):
    root = Path(tempfile.mkdtemp(prefix="factory-shiprev-"))
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "factory").mkdir()
    (root / "factory/project.md").write_text("Base branch: development\n" + (f"Ship review: {field}\n" if field is not None else ""))
    rounds = [{"n": 1, "reviews": {"code": "CHANGES"}}, {"n": 2, "reviews": reviews}]
    (root / "factory/board.json").write_text(json.dumps({"jobs": [{"id": "001-x", "rounds": rounds}]}))
    p = subprocess.run([sys.executable, F, "ship-review", "001-x"], cwd=root, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    out = json.loads(p.stdout)
    recorded = json.loads((root / "factory/board.json").read_text())["jobs"][0]["ship_review"]
    assert recorded == ("skipped" if out["skip"] else "ran"), (out, recorded)
    assert out["args"] == (["--skip", "review"] if out["skip"] else []), out
    return out["skip"]


ALL_PASS = {"security": "PASS", "code": "PASS", "uiux": "n/a", "database": "n/a"}
assert case("skip", ALL_PASS) is True
assert case("skip (trial)", ALL_PASS) is True
assert case("Skip", ALL_PASS) is True
assert case(None, ALL_PASS) is False, "default stays: review runs"
assert case("run", ALL_PASS) is False
assert case("", ALL_PASS) is False
assert case("skip", {**ALL_PASS, "code": "CHANGES"}) is False
assert case("skip", {**ALL_PASS, "security": "pending"}) is False
assert case("skip", {"code": "skipped", "security": "skipped"}) is False, "a quick round has no reviewer verdict"
assert case("skip", {"code": "n/a"}) is False, "nothing passed"
assert case("skip", {}) is False

p = subprocess.run([sys.executable, F, "ship-review", "999-none"], cwd=tempfile.mkdtemp(), capture_output=True, text=True)
assert p.returncode != 0
print("ok")
