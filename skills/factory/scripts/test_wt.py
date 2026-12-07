#!/usr/bin/env python3
"""`fctl.py wt`: a second checkout that shares factory/, with its own lock and jobs; --drop refuses anything that could lose work.
Run: python3 test_wt.py"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))
tmp = tempfile.TemporaryDirectory(prefix="factory-wt-test-")
root = Path(tmp.name).resolve()
env = {**os.environ, "FACTORY_WT_ROOT": str(root / "wts"), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", "GIT_TERMINAL_PROMPT": "0"}


def run(cwd, *a, check=True):
    r = subprocess.run(a, cwd=cwd, capture_output=True, text=True, env=env)
    assert not check or r.returncode == 0, (a, r.stdout, r.stderr)
    return r


def fctl(cwd, *a):
    return run(cwd, sys.executable, F, *a, check=False)


def js(r):
    return json.loads(r.stdout)


# a repo with origin/development, an ignored factory/ (dir-only pattern, the one a link does not match), .env.local, node_modules
run(root, "git", "init", "-q", "--bare", "origin.git")
run(root, "git", "clone", "-q", "origin.git", "main")
main = root / "main"
run(main, "git", "checkout", "-q", "-b", "development")
(main / ".gitignore").write_text("/factory/\nnode_modules/\n.env*\n.local/\n")
(main / "a.txt").write_text("base\n")
run(main, "git", "add", "-A")
run(main, "git", "commit", "-q", "-m", "init")
run(main, "git", "push", "-q", "origin", "development")
(main / "factory/jobs").mkdir(parents=True)
(main / "factory/board.json").write_text('{"jobs":[]}')
(main / "factory/project.md").write_text("Base branch: development\nWorktree links: .local/cfg.json\n")
(main / ".env.local").write_text("SECRET=do-not-read\n")
(main / ".local").mkdir()
(main / ".local/cfg.json").write_text("{}")
(main / "node_modules/pkg").mkdir(parents=True)
(main / "node_modules/pkg/index.js").write_text("module.exports = 1\n")

# --- create
r = fctl(main, "wt", "one")
assert r.returncode == 0, (r.stdout, r.stderr)
out = js(r)
wt = Path(out["path"])
assert wt == root / "wts/main/one" and wt.is_dir(), out
assert (wt / "factory").is_symlink() and (wt / "factory").resolve() == (main / "factory").resolve()
assert (wt / ".env.local").is_symlink() and (wt / ".env.local").resolve() == (main / ".env.local").resolve()  # linked, never copied
assert (wt / ".local/cfg.json").is_symlink(), out["linked"]  # project.md `Worktree links:`
nm = wt / "node_modules"
assert nm.is_dir() and not nm.is_symlink() and (nm / "pkg/index.js").read_text() == "module.exports = 1\n"  # a link breaks `next dev`
assert not run(wt, "git", "symbolic-ref", "-q", "HEAD", check=False).returncode == 0  # detached: the job's start-branch makes the branch
assert run(wt, "git", "status", "--short").stdout.strip() == "", run(wt, "git", "status", "--short").stdout
assert run(wt, "git", "add", "-A", "--dry-run").stdout.strip() == ""  # the factory/ link can never be staged
assert any("exclude" in n for n in out["notes"]), out  # a dir-only ignore did not match the link, so it was added

# --- the factory/ ignore check works through the link, and a worktree is not the main checkout
d = js(fctl(wt, "doctor"))
assert not [p for p in d["problems"] if "not ignored" in p], d["problems"]
assert fctl(wt, "wt", "two").returncode == 2  # F wt only from the main checkout

# --- one session lock per worktree: the same factory/ no longer makes the second session wait
assert fctl(main, "lock", "acquire", "--session", "A", "--job", "001").returncode == 0
assert fctl(wt, "lock", "acquire", "--session", "B", "--job", "002").returncode == 0, "a worktree must have its own lock"
assert (main / "factory/.lock").exists() and (main / "factory/.lock.one").exists()
assert fctl(wt, "lock", "acquire", "--session", "C").returncode == 3  # but one session per worktree

# --- jobs belong to one checkout each
assert fctl(main, "job-new", "alpha", "Alpha", "feat/alpha").returncode == 0
assert fctl(wt, "job-new", "beta", "Beta", "feat/beta").returncode == 0
jobs = json.loads((main / "factory/board.json").read_text())["jobs"]
assert [j["id"] for j in jobs] == ["001-alpha", "002-beta"], jobs  # shared board, one numbering
assert "worktree" not in jobs[0] and jobs[1]["worktree"] == {"slug": "one", "path": str(wt)}, jobs
dm, dw = js(fctl(main, "doctor")), js(fctl(wt, "doctor"))
assert dm["open_jobs"] == ["001-alpha:intake"] and dm["elsewhere"] == ["002-beta:intake (one)"], dm
assert dw["open_jobs"] == ["002-beta:intake"] and dw["elsewhere"] == ["001-alpha:intake (main checkout)"], dw
b = json.loads(fctl(main, "start-branch", "gamma", "feat").stdout)  # rule 5 is per checkout: beta (in the worktree) does not block main
assert b["ok"] is False and "001-alpha" in b["why"] and "002-beta" not in b["why"], b
h = fctl(main, "health", "--json")
assert h.returncode == 0
# a job in another worktree has a live lock there: it is not reported stuck from here
for j in jobs:
    j["updated"] = "2026-01-01T00:00:00Z"
(main / "factory/board.json").write_text(json.dumps({"jobs": jobs}))
stuck = json.loads(fctl(main, "health", "--json").stdout)["stuck"]
assert not [x for x in stuck if x["job"] == "002-beta"], stuck  # 002's lock is .lock.one with a fresh heartbeat

# a job in another checkout whose lock went stale is reported with where it lives, and never handed to autoresume (act None)
jobs[1]["stage"] = "build"
(main / "factory/board.json").write_text(json.dumps({"jobs": jobs}))
(main / "factory/.lock.one").write_text(json.dumps({"session": "B", "job": "002", "heartbeat": "2020-01-01T00:00:00Z"}))
e = [x for x in json.loads(fctl(main, "health", "--json").stdout)["stuck"] if x["job"] == "002-beta"]
assert len(e) == 1 and e[0]["act"] is None and f"cd '{wt}' && claude" in e[0]["text"], e
(main / "factory/.lock").write_text(json.dumps({"session": "A", "job": "001", "heartbeat": "2020-01-01T00:00:00Z"}))
e = [x for x in json.loads(fctl(wt, "health", "--json").stdout)["stuck"] if x["job"] == "001-alpha"]
assert len(e) == 1 and e[0]["text"].endswith("(it lives in the main checkout)") and e[0]["act"] is None, e
e = [x for x in json.loads(fctl(wt, "health", "--json").stdout)["stuck"] if x["job"] == "002-beta"]
assert len(e) == 1 and e[0]["act"] == "/factory resume 002-beta", e  # in its own worktree it is resumable
assert fctl(wt, "lock", "release", "--session", "B").returncode == 0

# --- cap
assert fctl(main, "wt", "two").returncode == 0
r = fctl(main, "wt", "three")
assert r.returncode == 2 and "2 worktrees already" in js(r)["why"], r.stdout
assert fctl(main, "wt", "Bad Slug").returncode == 2

# --- drop refusals (session B ends first; its live lock has its own refusal below)
assert fctl(wt, "lock", "release", "--session", "B").returncode == 0
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 2 and "002-beta is still open" in js(r)["why"], r.stdout
fctl(main, "board", "002-beta", "set", 'stage="shipped"')
(wt / "dirty.txt").write_text("x")
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 2 and "uncommitted" in js(r)["why"], r.stdout
(wt / "dirty.txt").unlink()
run(wt, "git", "switch", "-q", "-c", "feat/beta", "--no-track", "origin/development")
(wt / "b.txt").write_text("b\n")
run(wt, "git", "add", "-A")
run(wt, "git", "commit", "-q", "-m", "beta")
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 2 and "no remote branch" in js(r)["why"], r.stdout  # no PR, never pushed
run(wt, "git", "push", "-q", "origin", "feat/beta")
(wt / "c.txt").write_text("c\n")
run(wt, "git", "add", "-A")
run(wt, "git", "commit", "-q", "-m", "more")
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 2 and "1 commit(s)" in js(r)["why"], r.stdout  # pushed once, one commit since
assert wt.exists()
r = fctl(main, "wt", "ghost", "--drop")
assert r.returncode == 2 and "not a worktree made by" in js(r)["why"], r.stdout  # not one it made
r = fctl(main, "wt", "main", "--drop")
assert r.returncode == 2 and "not a worktree made by" in js(r)["why"], r.stdout
r = fctl(wt, "wt", "one", "--drop")
assert r.returncode == 2 and "from the main checkout" in js(r)["why"], r.stdout and wt.exists()  # never from inside the folder it deletes

# --- a stale lock does not block drop only when its heartbeat is old; a live session does
(main / "factory/.lock.one").write_text(json.dumps({"session": "S", "job": "002", "heartbeat": "2999-01-01T00:00:00Z"}))
run(wt, "git", "push", "-q", "origin", "feat/beta")
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 2 and "holds this worktree's lock" in js(r)["why"], r.stdout
(main / "factory/.lock.one").write_text(json.dumps({"session": "S", "job": "002", "heartbeat": "2020-01-01T00:00:00Z"}))

# --- drop succeeds when everything is on origin; the main checkout's factory/ is untouched
run(wt, "git", "push", "-q", "origin", "feat/beta")
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 0, (r.stdout, r.stderr)
assert not wt.exists() and js(r)["branch"] == "feat/beta"
assert (main / "factory/board.json").exists() and (main / "factory/jobs").is_dir(), "drop reached through the link"
assert (main / ".env.local").read_text() == "SECRET=do-not-read\n" and (main / "node_modules/pkg/index.js").exists()
assert "feat/beta" not in run(main, "git", "branch").stdout
assert str(wt) not in run(main, "git", "worktree", "list").stdout
assert not (main / "factory/.lock.one").exists()  # the lock went with it: the slug can be reused
assert fctl(main, "wt", "three").returncode == 0  # the slot is free again
assert fctl(main, "wt", "one").returncode == 2  # still capped at 2 (two + three)
fctl(main, "wt", "three", "--drop")
r = fctl(main, "wt", "one")
assert r.returncode == 0, r.stdout
wt = Path(js(r)["path"])
assert fctl(wt, "lock", "acquire", "--session", "N").returncode == 0, "a reused slug must not start LOCKED"
fctl(wt, "lock", "release", "--session", "N")

# --- a commit made on a DETACHED worktree (what `F wt` creates) is never lost
(wt / "d.txt").write_text("d\n")
run(wt, "git", "add", "-A")
run(wt, "git", "commit", "-q", "-m", "detached work")
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 2 and "no remote branch" in js(r)["why"] and wt.exists(), r.stdout
run(wt, "git", "push", "-q", "origin", "HEAD:refs/heads/feat/detached")
r = fctl(main, "wt", "one", "--drop")  # now on a remote branch: allowed, and there is no branch to delete
assert r.returncode == 0 and js(r)["branch"] is None, r.stdout

# --- MERGED is not a free pass: a fake gh says merged, but the worktree has a commit the PR head does not contain
r = fctl(main, "wt", "one")
wt = Path(js(r)["path"])
run(wt, "git", "switch", "-q", "-c", "feat/reused", "--no-track", "origin/development")
(wt / "e.txt").write_text("e\n")
run(wt, "git", "add", "-A")
run(wt, "git", "commit", "-q", "-m", "merged part")
merged_oid = run(wt, "git", "rev-parse", "HEAD").stdout.strip()
(wt / "f.txt").write_text("f\n")
run(wt, "git", "add", "-A")
run(wt, "git", "commit", "-q", "-m", "after the merge")  # same branch name reused: newer than the PR head
bin_ = root / "fakebin"
bin_.mkdir()
(bin_ / "gh").write_text(f'#!/bin/sh\necho \'{{"state":"MERGED","headRefOid":"{merged_oid}"}}\'\n')
(bin_ / "gh").chmod(0o755)
genv = {**env, "PATH": f"{bin_}:{env['PATH']}"}
head_oid = run(wt, "git", "rev-parse", "HEAD").stdout.strip()
for state in ("OPEN", "CLOSED"):  # a PR that was not merged proves nothing, even when its head contains HEAD
    (bin_ / "gh").write_text(f'#!/bin/sh\necho \'{{"state":"{state}","headRefOid":"{head_oid}"}}\'\n')
    r = subprocess.run([sys.executable, F, "wt", "one", "--drop"], cwd=main, capture_output=True, text=True, env=genv)
    assert r.returncode == 2 and "no remote branch" in js(r)["why"] and wt.exists(), (state, r.stdout)
(bin_ / "gh").write_text(f'#!/bin/sh\necho \'{{"state":"MERGED","headRefOid":"{merged_oid}"}}\'\n')
r = subprocess.run([sys.executable, F, "wt", "one", "--drop"], cwd=main, capture_output=True, text=True, env=genv)
assert r.returncode == 2 and "no remote branch" in js(r)["why"] and wt.exists(), r.stdout  # newer commit: refused despite MERGED
run(wt, "git", "reset", "-q", "--hard", merged_oid)  # nothing newer than what the PR merged
r = subprocess.run([sys.executable, F, "wt", "one", "--drop"], cwd=main, capture_output=True, text=True, env=genv)
assert r.returncode == 0 and js(r)["pr"] == "MERGED" and js(r)["branch"] == "feat/reused", (r.stdout, r.stderr)  # squash-merged: on no remote, in a merged PR

# --- the base branch is never deleted, whatever the worktree was on
r = fctl(main, "wt", "one")
wt = Path(js(r)["path"])
run(wt, "git", "switch", "-q", "-c", "develop", "--no-track", "origin/development")
r = fctl(main, "wt", "one", "--drop")
assert r.returncode == 0 and js(r)["branch"] is None and "develop" in run(main, "git", "branch").stdout, r.stdout

# --- a linked folder is skipped (a `dir/` ignore would not match the link); files are linked
(main / "factory/project.md").write_text("Base branch: development\nWorktree links: .local, .local/cfg.json\n")
r = fctl(main, "wt", "one")
wt = Path(js(r)["path"])
assert js(r)["linked"].count(".local/cfg.json") == 1 and ".local" not in js(r)["linked"], js(r)
assert run(wt, "git", "status", "--short").stdout.strip() == "", run(wt, "git", "status", "--short").stdout
fctl(main, "wt", "one", "--drop")

# --- a job that shipped from a worktree still chains: its next phase starts in the main checkout (act kept, no "lives in" note)
fake = root / "ghmerged"
fake.mkdir()
(fake / "gh").write_text("#!/bin/sh\necho MERGED\n")
(fake / "gh").chmod(0o755)
(main / "factory/project.md").write_text("Base branch: development\nAutopilot: yes\n")
(main / "factory/backlog.md").write_text("# Backlog\n- [ ] Phase 2: totals (from 003-gamma)\n")
board = json.loads((main / "factory/board.json").read_text())
board["jobs"].append({"id": "003-gamma", "title": "G", "stage": "shipped", "branch": "feat/gamma", "rounds": [], "autoship_tried": True,
                      "started": "2026-01-01T00:00:00Z", "updated": "2026-01-01T00:00:00Z", "ship": {"pr_url": "https://github.com/o/r/pull/9"},
                      "worktree": {"slug": "one", "path": str(root / "wts/main/one")}})
(main / "factory/board.json").write_text(json.dumps(board))
r = subprocess.run([sys.executable, F, "health", "--json"], cwd=main, capture_output=True, text=True, env={**env, "PATH": f"{fake}:{env['PATH']}"})
e = [x for x in json.loads(r.stdout)["stuck"] if x["job"] == "003-gamma"]
assert len(e) == 1 and e[0]["act"] == "/factory Phase 2: totals (from 003-gamma)" and "lives in" not in e[0]["text"], e

# --- the agent-view guard still applies
av = root / "main/.claude/worktrees/bg-1"
av.mkdir(parents=True)
run(av, "git", "init", "-q")
r = fctl(av, "wt", "x")
assert r.returncode == 2 and "refuses to run in a .claude/worktrees/" in r.stderr, (r.returncode, r.stderr)

tmp.cleanup()
print("ok")
