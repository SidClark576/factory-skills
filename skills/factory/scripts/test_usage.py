#!/usr/bin/env python3
"""`fctl.py usage` counts bb workflow agents (their own top-level sessions) by role, and only for this job's runs.
Run: python3 test_usage.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
root = Path(tempfile.mkdtemp(prefix="factory-usage-"))
(root / "factory").mkdir()
(root / "factory/board.json").write_text(json.dumps({"jobs": [{"id": "040-x", "started": "2026-11-10T15:00:00Z", "rounds": []}]}))
proj = root / "proj"; proj.mkdir()


def session(name, prompt, out_tokens, ts="2026-11-10T16:00:00Z"):
    lines = [{"type": "user", "message": {"content": prompt}},
             {"type": "assistant", "timestamp": ts, "message": {"id": name, "usage": {"input_tokens": 0, "output_tokens": out_tokens}}}]
    (proj / f"{name}.jsonl").write_text("\n".join(json.dumps(x) for x in lines))


head = "[BB workflow factory-loop · run wfr_aaa]\n\n"
session("b", head + "Work in /r. You are factory-builder. job: factory/jobs/040-x", 100)
session("c", head + "You are the factory clerk. No judgment: run F next.", 10)
session("s", head + "Run one review agent as its own bb thread.", 20)
session("o", "[BB workflow factory-loop · run wfr_bbb]\n\nYou are factory-builder. job: factory/jobs/041-other", 999)
session("late", head + "You are factory-code. job: factory/jobs/040-x", 7, ts="2026-11-12T00:00:00Z")
r = subprocess.run([sys.executable, F, "usage", "040-x", "--until", "2026-11-11T00:00:00Z", "--project", str(proj)],
                   cwd=root, capture_output=True, text=True)
assert r.returncode == 0, r.stderr
by = json.loads((root / "factory/board.json").read_text())["jobs"][0]["usage"]["by_agent"]
assert by["builder"]["units"] == 500 and by["clerk"]["units"] == 50 and by["second-opinion"]["units"] == 100, by
assert by.get("code", {}).get("units", 0) == 0, "a call after --until is not counted"
assert sum(v["units"] for v in by.values()) == 650, "another job's run (wfr_bbb) is not counted"
print("ok")

# Claude Code's Workflow tool: agents one level down, typed in their .meta.json
main = proj / "m.jsonl"
main.write_text(json.dumps({"type": "user", "message": {"content": "/factory"}}))
wfd = proj / "m" / "subagents" / "workflows" / "wf_x"; wfd.mkdir(parents=True)
for name, meta, out in (("agent-b1", {"agentType": "factory-builder"}, 30), ("agent-c1", {"agentType": "workflow-subagent", "description": "clerk 1"}, 4)):
    (wfd / f"{name}.jsonl").write_text(json.dumps({"type": "assistant", "timestamp": "2026-11-10T16:00:00Z", "message": {"id": name, "usage": {"input_tokens": 0, "output_tokens": out}}}))
    (wfd / f"{name}.meta.json").write_text(json.dumps(meta))
r = subprocess.run([sys.executable, F, "usage", "040-x", "--until", "2026-11-11T00:00:00Z", "--project", str(proj)], cwd=root, capture_output=True, text=True)
assert r.returncode == 0, r.stderr
by = json.loads((root / "factory/board.json").read_text())["jobs"][0]["usage"]["by_agent"]
assert by["builder"]["units"] == 500 + 150 and by["clerk"]["units"] == 50 + 20, by
print("ok")

empty = root / "empty"; empty.mkdir()
r = subprocess.run([sys.executable, F, "usage", "040-x", "--project", str(empty)], cwd=root, capture_output=True, text=True)
assert r.returncode == 0 and "kept" in r.stdout, r.stdout + r.stderr
j = json.loads((root / "factory/board.json").read_text())["jobs"][0]
assert j["tokens"] == 650 + 170 and j["usage"]["units"] == 820, j["tokens"]
print("ok")

