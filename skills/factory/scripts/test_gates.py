#!/usr/bin/env python3
import json, os, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
F = str(HERE / "fctl.py")
sys.path.insert(0, str(HERE))
home = Path(tempfile.mkdtemp(prefix="factory-gates-")).resolve()
repo = home / "Documents" / "app"
fd = repo / "factory"
ENV = {**os.environ, "HOME": str(home)}


def w(rel, text):
    p = fd / "jobs" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def ts(iso):
    return int(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp())


fd.mkdir(parents=True)
subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
(fd / "project.md").write_text("x\n")
jobs = [
    {"id": "001-multi", "branch": "feat/multi", "started": "2026-11-10T10:00:00Z", "false_alarms": {"code": 0, "database": 2},
     "rounds": [{"n": 1}, {"n": 2, "slopgate": "WORSE"}, {"n": 3, "slopgate": "OK"}]},
    {"id": "002-sec", "branch": "feat/shared", "started": "2026-11-10T11:00:00Z", "false_alarms": {"security": 3}, "rounds": [{"n": 1}, {"n": 2}]},
    {"id": "003-noreview", "branch": "feat/shared", "started": "2026-11-15T10:00:00Z", "rounds": []},
]
(fd / "board.json").write_text(json.dumps({"jobs": jobs}))
(fd / "board.archive.json").write_text(json.dumps({"jobs": [
    {"id": "004-old", "branch": "feat/old", "started": "2026-10-05T10:00:00Z", "rounds": [{"n": 1}]}]}))
(fd / "escaped.md").write_text("# Escaped bugs\n- 2026-11-20 · 001-multi · security · token leaked in a log line\n"
                               "- 2026-10-06 · 004-old · ui · save button gone on phones\n")

w("001-multi/rounds/1/gate.md", "GATE: FAIL\nRound 1.\n\n## Checks\n- lint (`npm run lint`): FAIL, new against baseline\n"
  "- test (`npm test`): pass\n\n## Protected paths and tests\n- BLOCKING: weakened test: a.test.ts: `it.skip(`\n")
w("001-multi/rounds/2/gate.md", "GATE: PASS\nRound 2.\n\n## Checks\n- lint (`npm run lint`): pass\n")
w("001-multi/rounds/2/slow-checks.md", "SLOW: FAIL\nRound 2.\n\n## Checks\n- e2e (`npm run e2e`): FAIL, new against baseline: login.spec.ts\n")
w("001-multi/rounds/2/code.md", "VERDICT: CHANGES\n\n## Findings\n- CODE-1: null deref in save()\n- CODE-2: dead branch\n\nFalse alarms: 0\n")
w("001-multi/rounds/2/security.md", "VERDICT: PASS\n\n## Checked\n- the new route checks the session.\n\nFalse alarms: 0\n")
w("001-multi/rounds/2/uiux.md", "VERDICT: PASS\nAuto-pass: no UI in this delta.\nFalse alarms: 0\n")
w("001-multi/rounds/2/database.md", "**VERDICT: CHANGES**\n\n- DB-1: missing index on orders.store_id\n")
w("001-multi/rounds/3/gate.md", "GATE: PASS\nRound 3.\n")
w("001-multi/rounds/3/slow-checks.md", "SLOW: PASS\nRound 3.\n")
w("001-multi/rounds/3/code.md", "VERDICT: PASS\n\n## Earlier findings\n- CODE-1: fixed. save() guards null.\n"
  "- **CODE-2** — withdrawn, the branch is reached from the importer.\n\nFalse alarms: 1\n")
w("001-multi/rounds/3/database.md", "VERDICT: PASS\n\n## Earlier findings\n- DB-1 was fixed by the new migration.\n")
w("001-multi/decision.round1.md", "ESCALATE\n\n- Escalate because: review.\n")
w("001-multi/decision.md", "APPROVE\n\n- Evidence: all green.\n")
w("002-sec/rounds/1/security.md", "VERDICT: CHANGES\n\n- SEC-1: the export route skips the tenant check.\n\nFalse alarms: 0\nDisproved: 3\n")
w("002-sec/rounds/1/code.md", "VERDICT: PASS\n\nFalse alarms: 0\n")
w("002-sec/rounds/2/code.md", "VERDICT: PASS\nCarried from round 1: nothing in this delta touches the code lens.\n\nFalse alarms: 0\n")
w("002-sec/rounds/2/security.md", "VERDICT: PASS\n\n## Earlier findings\n- SEC-1: fixed, the route now scopes by tenant.\n\nFalse alarms: 0\n")
w("004-old/rounds/1/code.md", "VERDICT: CHANGES\n\n- CODE-1: off by one.\n")

db = home / ".no-mistakes/state.sqlite"
db.parent.mkdir()
con = sqlite3.connect(db)
con.executescript("""
create table repos (id text primary key, working_path text);
create table runs (id text primary key, repo_id text, branch text, created_at integer);
create table step_results (id text primary key, run_id text, step_name text, status text);
create table step_rounds (id text primary key, step_result_id text, trigger_type text, findings_json text, selected_finding_ids text);
""")
con.execute("insert into repos values ('r1', ?)", (str(repo),))
con.execute("insert into repos values ('r2', '/elsewhere')")
for run, branch, at in (("run1", "feat/multi", "2026-11-11T00:00:00"), ("run2", "feat/shared", "2026-11-13T00:00:00"),
                        ("run3", "feat/shared", "2026-11-16T00:00:00"), ("runx", "feat/multi", "2026-11-11T00:00:00")):
    con.execute("insert into runs values (?, ?, ?, ?)", (run, "r2" if run == "runx" else "r1", branch, ts(at)))
review_found = json.dumps({"findings": [{"id": "review-1"}, {"id": "review-2"}]})
for sid, run, step, status, rounds in (
        ("s1", "run1", "review", "completed", [("initial", review_found, None), ("auto_fix", review_found, '["review-1"]')]),
        ("s2", "run1", "ci", "completed", [("initial", None, None), ("auto_fix", None, "[]")]),
        ("s3", "run1", "lint", "pending", []),
        ("s4", "run2", "review", "completed", [("initial", '{"findings": null}', None)]),
        ("s5", "run3", "review", "completed", [("initial", "not json", None)]),
        ("s6", "run3", "test", "completed", [("initial", '{"findings": [{"id": "test-1"}]}', None), ("auto_fix", None, '["test-1"]')]),
        ("sx", "runx", "review", "failed", [("auto_fix", review_found, '["review-1"]')])):
    con.execute("insert into step_results values (?, ?, ?, ?)", (sid, run, step, status))
    for i, (trig, fj, sel) in enumerate(rounds):
        con.execute("insert into step_rounds values (?, ?, ?, ?, ?)", (f"{sid}-{i}", sid, trig, fj, sel))
con.commit()
con.close()

import gates  # noqa: E402

rep = gates.report([repo], "2026-11-01", "2026-12-01", db)
g = {x["gate"]: x for x in rep["gates"]}


def row(k):
    return {f: g[k][f] for f in ("ran", "jobs_ran", "blocked", "new", "fixed", "withdrawn", "unique")}


assert rep["jobs"] == 3, rep["jobs"]
assert row("gate") == {"ran": 3, "jobs_ran": 1, "blocked": 1, "new": 2, "fixed": 2, "withdrawn": None, "unique": 0}, row("gate")
assert row("slow") == {"ran": 2, "jobs_ran": 1, "blocked": 1, "new": 1, "fixed": 1, "withdrawn": None, "unique": 0}, row("slow")
assert row("code") == {"ran": 3, "jobs_ran": 2, "blocked": 1, "new": 2, "fixed": 1, "withdrawn": 1, "unique": 0}, row("code")
assert row("security") == {"ran": 3, "jobs_ran": 2, "blocked": 1, "new": 1, "fixed": 1, "withdrawn": 0, "unique": 1}, row("security")
assert g["security"]["unique_jobs"] == ["002-sec"]
assert gates._review({"started": "2026-11-20", "false_alarms": {"security": 2}}, [], "security")["withdrawn"] == 2
assert gates._review({"started": "2026-11-01", "false_alarms": {"security": 2}}, [], "security")["withdrawn"] == 0
assert row("uiux") == {"ran": 0, "jobs_ran": 0, "blocked": 0, "new": 0, "fixed": 0, "withdrawn": 0, "unique": 0}, row("uiux")
assert row("database") == {"ran": 2, "jobs_ran": 1, "blocked": 1, "new": 1, "fixed": 1, "withdrawn": 2, "unique": 0}, row("database")
assert row("slopcheck") == {"ran": 2, "jobs_ran": 1, "blocked": 1, "new": 1, "fixed": 1, "withdrawn": None, "unique": 0}, row("slopcheck")
assert row("approver") == {"ran": 2, "jobs_ran": 1, "blocked": 1, "new": 1, "fixed": 1, "withdrawn": None, "unique": 0}, row("approver")
assert row("no-mistakes") == {"ran": 3, "jobs_ran": 3, "blocked": 2, "new": 3, "fixed": 3, "withdrawn": None, "unique": 1}, row("no-mistakes")
assert g["no-mistakes"]["unique_jobs"] == ["003-noreview"]
assert rep["no_mistakes_steps"] == {"review": {"ran": 3, "blocked": 1, "new": 2, "fixed": 1}, "test": {"ran": 1, "blocked": 1, "new": 1, "fixed": 1},
                                    "ci": {"ran": 1, "blocked": 1, "new": 0, "fixed": 1}}, rep["no_mistakes_steps"]
assert list(rep["no_mistakes_steps"]) == ["review", "test", "ci"]
assert [e["job"] for e in rep["escaped"]] == ["001-multi"] and rep["escaped"][0]["category"] == "security"

wide = gates.report([repo], "2026-09-01", "2026-12-01", db)
gw = {x["gate"]: x for x in wide["gates"]}
assert wide["jobs"] == 4 and gw["code"]["unique_jobs"] == ["004-old"] and gw["code"]["new"] == 3 and len(wide["escaped"]) == 2
assert gates.report([repo], "2026-11-01", "2026-12-01", home / "missing.sqlite")["gates"][-1]["ran"] == 0

md = gates.markdown(rep, "2026-11")
assert md.startswith("# Factory gates, 2026-11\n") and "3 jobs started 2026-11-01 to 2026-11-30" in md, md
assert "| Security review | 3 | 1 | 1 | 1 | 0 | 1 |" in md and "| Escaped (missed by every gate) | - | - | 1 |" in md, md
assert "- 1 bug escaped every gate: 001-multi (security)." in md, md
assert "- Security review had 1 unique catch, blocks no other gate made: 002-sec." in md, md
assert "no-mistakes fixes by step: review 1 (blocked 1 of 3), test 1 (blocked 1 of 1), ci 1 (blocked 1 of 1)." in md, md
assert sum(l.startswith("- ") for l in md.split("| Escaped")[1].splitlines()) <= 3

busy = {**rep, "escaped": [], "gates": [{**x, "jobs_ran": 6, "blocked": 0, "unique": 0} if x["gate"] == "gate" else x for x in rep["gates"]]}
assert gates.observations(busy)[0] == "Script gate blocked 0 of 6 jobs: a candidate to cut or retune.", gates.observations(busy)

cmp = gates.compare([repo], date(2026, 11, 30), db)
assert cmp["current"]["since"] == "2026-11-01" and cmp["current"]["until"] == "2026-12-01" and cmp["current"]["jobs"] == 3
assert cmp["previous"]["since"] == "2026-10-02" and cmp["previous"]["until"] == "2026-11-01" and cmp["previous"]["jobs"] == 1


def f(*a, cwd=repo):
    return subprocess.run([sys.executable, F, "gates", *a], cwd=cwd, capture_output=True, text=True, env=ENV)


p = f("--since", "2026-11-01", "--json")
assert p.returncode == 0, p.stdout + p.stderr
out = json.loads(p.stdout)
assert out["repos"] == ["app"] and out["jobs"] == 3 and {x["gate"]: x["unique"] for x in out["gates"]}["no-mistakes"] == 1
p = f("--month", "2026-11", "--markdown", "--repo", "all", cwd=home)
assert p.returncode == 0 and "| Approver | 2 | 1 | 1 | 1 | - | 0 |" in p.stdout, p.stdout + p.stderr
p = f("--month", "2026-10", "--repo", str(repo), "--markdown", cwd=home)
assert "1 jobs started 2026-10-01 to 2026-10-31" in p.stdout, p.stdout
p = f("--since", "2026-11-01")
assert p.stdout.startswith("3 jobs started since 2026-11-01 in app\n") and "| Code review | 3 | 1 | 2 | 1 | 1 | 0 |" in p.stdout, p.stdout
for bad in (["--month", "2026-13"], ["--since", "11/01"], ["--since", "2026-11-01", "--month", "2026-11"], ["--json", "--markdown"], ["--what"],
            ["--repo"]):
    assert f(*bad).returncode == 2, bad
assert f("--repo", str(home)).returncode == 2

with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
srv = subprocess.Popen([sys.executable, F, "serve", str(port)], cwd=repo, env=ENV, stdout=subprocess.DEVNULL)
try:
    for _ in range(50):
        try:
            body = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/gates.json", timeout=2).read())
            break
        except OSError:
            time.sleep(0.1)
    assert set(body) == {"current", "previous"} and [x["gate"] for x in body["current"]["gates"]] == [k for k, _ in gates.GATES], body
finally:
    srv.terminate()
    srv.wait()
print("ok test_gates")
