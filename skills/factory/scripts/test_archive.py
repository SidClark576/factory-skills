#!/usr/bin/env python3
"""`fctl.py archive`: media goes only from old finished jobs, text files and input images stay, live jobs are untouched, old board
entries move to board.archive.json and still count (next id, issues, chain lines, backup, bench), a second run and a dry run
change nothing. Run: python3 test_archive.py"""
import json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
F = str(HERE / "fctl.py")
r = Path(tempfile.mkdtemp(prefix="factory-archive-")).resolve()
subprocess.run(["git", "init", "-q"], cwd=r, check=True)
fac = r / "factory"
(fac / "jobs").mkdir(parents=True)
(fac / "project.md").write_text("Base branch: development\n")
(fac / "backlog.md").write_text("- [ ] p2 (from 010-chain)\n")
MEDIA = ("rounds/1/shots/a.png", "rounds/1/shots/walk.webm", "ship.log", "trace.zip", "rounds/1/shots/print.PDF", "local/review-shots/r.png")
# kept: what agents and the engine read back, images outside a *shots folder (inputs the user or the spec gave the job),
# and everything under a folder named ref at any depth, shots and logs included
TEXT = ("report.md", "slop.json", "notes.txt", "map.diff", "rounds/1/diff.patch", "rounds/1/delta.paths", "rounds/1/code.md",
        "paper.jpg", "ref/target.png", "rounds/1/target.png", "ref/review-shots/r.png", "ref/run.log", "rounds/1/ref/shots/deep.png")


def iso(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def job(i, stage, days, log=True, **kw):
    for f in MEDIA + TEXT:
        p = fac / "jobs" / i / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x" * 10)
    return {"id": i, "stage": stage, "started": iso(days + 1), "updated": iso(days), "minutes": 30,
            "usage": {"units": 1000, "by_agent": {"builder": {"units": 600, "calls": 3}}},
            **({"stage_log": [{"stage": "intake", "at": iso(days + 1)}, {"stage": stage, "at": iso(days)}]} if log else {}), **kw}


def run(*a):
    p = subprocess.run([sys.executable, F, *a], cwd=r, capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def state():
    return {str(p.relative_to(fac)): p.read_bytes() for p in sorted(fac.rglob("*")) if p.is_file()}


def has(i, files):
    return [f for f in files if (fac / "jobs" / i / f).exists()]


def ids(name):
    return [j["id"] for j in json.loads((fac / name).read_text())["jobs"]]


jobs = [job("001-old", "shipped", 45, issue={"number": 7}), job("002-mid", "cancelled", 20), job("003-new", "shipped", 3),
        job("004-live", "build", 60), job("005-nolog", "shipped", 90, log=False), job("006-failed", "failed", 90),
        job("007-relog", "shipped", 90), job("008_odd", "shipped", 90), job("009-link", "shipped", 60),
        job("010-chain", "shipped", 60, autoship_tried=True, ship={"pr_url": "https://github.com/o/r/pull/5"})]
jobs[6]["stage_log"][-1]["stage"] = "report"   # shipped by hand: the log never saw it, so there is no finish date
outside = Path(tempfile.mkdtemp(prefix="factory-archive-outside-"))   # a job folder that is a link: nothing behind it is deleted
(outside / "shots").mkdir(); (outside / "shots/keep.png").write_text("x"); (outside / "keep.log").write_text("x")
shutil.rmtree(fac / "jobs/009-link"); (fac / "jobs/009-link").symlink_to(outside)
(fac / "board.json").write_text(json.dumps({"jobs": jobs}))
(fac / "jobs/001-old/link.log").symlink_to(fac / "jobs/004-live/report.md")   # a linked file is never deleted or followed
LIVE = ["002-mid", "003-new", "004-live", "005-nolog", "006-failed", "007-relog", "008_odd", "010-chain"]

# dry run: says what it would do, changes nothing (not even a lock file)
before = state()
code, out = run("archive", "--dry-run")
assert code == 0 and state() == before and not (fac / ".board.lock").exists(), out
assert "001-old shipped 45d ago: 6 files, 60 bytes (0.0 MB); board entry -> board.archive.json" in out, out
assert "002-mid cancelled 20d ago: 6 files, 60 bytes (0.0 MB)\n" in out and "003-new" not in out, out
assert "009-link shipped 60d ago: board entry -> board.archive.json" in out and "010-chain shipped 60d ago: 6 files, 60 bytes (0.0 MB)\n" in out, out
for why in ("004-live (stage build)", "005-nolog (no finish date in stage_log)", "006-failed (stage failed)", "007-relog (no finish date in stage_log)",
            "008_odd (unexpected id)", "010-chain (board entry stays: its next phase waits on a merge)"):
    assert f"skip {why}" in out, (why, out)
assert "would delete 18 media files (0.0 MB) in 4 jobs, 2 board entries would move" in out and "6 skipped" in out, out

# a session's lock on this checkout: a real run refuses, a dry run says so
(fac / ".lock").write_text(json.dumps({"session": "s", "job": "004-live", "heartbeat": iso(0)}))
code, out = run("archive")
assert code == 3 and out.startswith("LOCKED job=004-live") and state() == {**before, ".lock": (fac / ".lock").read_bytes()}, out
assert "a real run would refuse" in run("archive", "--dry-run")[1]
(fac / ".lock").unlink()

# for real: one summary line; media gone from the old finished jobs only, every text file and input image kept, links kept
code, out = run("archive")
assert code == 0 and len(out.splitlines()) == 1, out
assert out.startswith("archive: deleted 18 media files (0.0 MB) in 4 jobs, 2 board entries moved") and "004-live (stage build)" in out and "005-nolog" in out, out
for i in ("001-old", "002-mid", "010-chain"):
    assert has(i, MEDIA) == [] and has(i, TEXT) == list(TEXT), (i, has(i, MEDIA), has(i, TEXT))
for i in ("003-new", "004-live", "005-nolog", "006-failed", "007-relog", "008_odd"):   # too new, not finished, no finish date, odd id
    assert has(i, MEDIA + TEXT) == list(MEDIA + TEXT), i
assert (fac / "jobs/001-old/link.log").is_symlink() and (outside / "shots/keep.png").exists() and (outside / "keep.log").exists()
assert ids("board.archive.json") == ["001-old", "009-link"] and ids("board.json") == LIVE
assert json.loads((fac / "board.archive.json").read_text())["jobs"][0] == jobs[0], "the entry moves unchanged"

# a second run, and a dry run after it, change nothing
after = state()
code, out = run("archive")
assert code == 0 and out.startswith("archive: deleted 0 media files (0.0 MB) in 0 jobs, 0 board entries moved") and state() == after, out
assert run("archive", "--dry-run")[0] == 0 and state() == after

# the flags: media of an already archived job is still stripped later; a shorter --older moves more
(fac / "jobs/001-old/late.log").write_text("x")
assert "deleted 1 media files" in run("archive")[1] and not (fac / "jobs/001-old/late.log").exists()
code, out = run("archive", "--older", "10", "--media-older", "1")
assert code == 0 and ids("board.archive.json") == ["001-old", "009-link", "002-mid"] and has("003-new", MEDIA) == [] and has("003-new", TEXT) == list(TEXT), out
assert has("004-live", MEDIA) == list(MEDIA), "a live job is never touched, whatever the flags"
for bad in (["--older"], ["--older", "x"], ["--nope", "3"], ["--older", "3", "--older", "4"]):
    assert run("archive", *bad)[0] == 2, bad

# a run that died between the two writes left 002-mid in both files: the next run keeps one copy
b = json.loads((fac / "board.json").read_text()); b["jobs"].insert(0, jobs[1]); (fac / "board.json").write_text(json.dumps(b))
assert run("archive", "--older", "10")[0] == 0 and ids("board.archive.json") == ["001-old", "009-link", "002-mid"] and "002-mid" not in ids("board.json")

# the chain reads the archive: once an archived job owns the backlog line, 010-chain waits on nothing and moves
a = json.loads((fac / "board.archive.json").read_text()); a["jobs"][0]["chain_line"] = "p2 (from 010-chain)"; (fac / "board.archive.json").write_text(json.dumps(a))
assert run("archive")[0] == 0 and ids("board.archive.json")[-1] == "010-chain" and "010-chain" not in ids("board.json")

# readers that count every job: the next id skips archived numbers even when the job folder is gone and the live board is empty
(fac / "board.json").write_text(json.dumps({"jobs": []}))
for d in sorted((fac / "jobs").iterdir()):
    subprocess.run(["rm", "-rf", str(d)], check=True)
code, out = run("job-new", "next-one", "T", "feat/next-one")
assert (code, out) == (0, "011-next-one"), out
# `next` on an archived job says done; `board set` on it is refused (the live board is the only writable one)
assert json.loads(run("next", "001-old")[1]) == {"do": "done", "stage": "shipped"}, run("next", "001-old")
assert run("board", "001-old", "set", "ui=true") == (2, "no job 001-old")

# issues: an archived job still holds its issue (gh is a stub that lists issues 7 and 8)
bin_ = r / "bin"; bin_.mkdir()
(bin_ / "gh").write_text("#!/bin/sh\ncat <<'E'\n%s\nE\n" % json.dumps([{"number": n, "title": "t", "url": f"https://github.com/o/r/issues/{n}"} for n in (7, 8)]))
(bin_ / "gh").chmod(0o755)
p = subprocess.run([sys.executable, F, "issues"], cwd=r, capture_output=True, text=True, env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"})
assert [i["number"] for i in json.loads(p.stdout)["issues"]] == [8], p.stdout

# backup: a board emptied by `F archive` is backed up; a board that lost jobs the archive does not hold is refused
home = Path(tempfile.mkdtemp(prefix="factory-archive-home-"))


def backup(live):
    (fac / "board.json").write_text(json.dumps({"jobs": live}))
    p = subprocess.run([sys.executable, F, "backup"], cwd=r, capture_output=True, text=True, env={**os.environ, "HOME": str(home)})
    return p.returncode, p.stdout.strip()


code, out = backup([jobs[0]])   # the newest backup has 001-old on its board
assert code == 0 and (Path(out) / "board.archive.json").exists(), out
assert backup([])[0] == 0, "001-old is in the archive: empty on purpose"
assert backup([jobs[2]])[0] == 0
code, out = backup([])          # 003-new is in no archive: the board was wiped
assert code == 1 and "not backing up over it" in out, out

# bench.py: usage and timing stats cover archived jobs (units by agent, minutes, shipped count)
sys.path.insert(0, str(HERE))
import bench as B  # noqa: E402
B.repos = lambda: [r]
(fac / "board.json").write_text(json.dumps({"jobs": [jobs[2]]}))
out = B.bench()
assert out["factory"]["jobs"] == 5 and out["factory"]["shipped"] == 4 and out["factory"]["cancelled"] == 1, out["factory"]
assert out["factory"]["median_minutes"] == 30, out["factory"]
assert sum(B.units(j, "builder") for _, j, _ in B.jobs("0000")) == 3000, "builder units of live + archived jobs"
print("ok")
