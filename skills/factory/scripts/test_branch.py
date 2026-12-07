#!/usr/bin/env python3
"""The factory creates its job branch from origin/development and never works against main. Run: python3 test_branch.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def setup(base="development", with_dev=True):
    tmp = Path(tempfile.mkdtemp(prefix="factory-branch-"))
    origin, repo = tmp / "origin.git", tmp / "repo"
    sh(tmp, "git", "init", "-q", "--bare", "-b", "main", str(origin))
    sh(tmp, "git", "clone", "-q", str(origin), str(repo))
    for k, v in (("user.email", "t@t"), ("user.name", "t")):
        sh(repo, "git", "config", k, v)
    (repo / "README.md").write_text("main\n")
    sh(repo, "git", "add", ".")
    sh(repo, "git", "commit", "-qm", "init")
    sh(repo, "git", "push", "-q", "origin", "HEAD:main")
    if with_dev:
        sh(repo, "git", "switch", "-qc", "development")
        (repo / "dev.txt").write_text("only on development\n")
        sh(repo, "git", "add", ".")
        sh(repo, "git", "commit", "-qm", "dev work")
        sh(repo, "git", "push", "-q", "origin", "development")
        sh(repo, "git", "switch", "-q", "main")  # start somewhere else: the branch must still come from origin/development
    (repo / "factory").mkdir()
    (repo / ".git/info/exclude").write_text("/factory/\n")
    (repo / "factory/project.md").write_text(f"Base branch: {base} (feature branches come from it)\n")
    (repo / "factory/board.json").write_text('{"jobs": []}')
    return repo


def run(repo, *args):
    p = subprocess.run([sys.executable, F, *args], cwd=repo, capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


# happy path: fresh branch from origin/development, typed prefix, factory/ ignored for the dirty check
repo = setup()
code, out = run(repo, "start-branch", "csv-export", "feat")
assert code == 0, out
res = json.loads(out)
assert res["branch"] == "feat/csv-export" and res["base"] == "development", res
assert sh(repo, "git", "branch", "--show-current") == "feat/csv-export"
assert (repo / "dev.txt").exists(), "branch must start from origin/development, not main"
assert sh(repo, "git", "rev-parse", "HEAD") == sh(repo, "git", "rev-parse", "origin/development")

# name clash -> -2
sh(repo, "git", "switch", "-q", "main")
code, out = run(repo, "start-branch", "csv-export", "feat")
assert code == 0 and json.loads(out)["branch"] == "feat/csv-export-2", out

# fix/chore prefixes; bad kind and bad slug refused
code, out = run(repo, "start-branch", "login-loop", "fix")
assert code == 0 and json.loads(out)["branch"] == "fix/login-loop", out
assert run(repo, "start-branch", "x", "hotfix")[0] == 2
assert run(repo, "start-branch", "Bad Slug", "feat")[0] == 2

# uncommitted changes: stop and report them (exit 3), touch nothing; --carry brings them along
repo = setup()
(repo / "README.md").write_text("edited\n")
code, out = run(repo, "start-branch", "carry-test", "feat")
assert code == 3 and "README.md" in json.loads(out)["dirty"][0], out
assert sh(repo, "git", "branch", "--show-current") == "main"
code, out = run(repo, "start-branch", "carry-test", "feat", "--carry")
assert code == 0 and sh(repo, "git", "branch", "--show-current") == "feat/carry-test", out

# an open job owns the checkout: refuse before looking at the tree, so "carry" can never move its work to a new job
repo = setup()
(repo / "factory/board.json").write_text('{"jobs": [{"id": "003-old", "stage": "report"}]}')
(repo / "README.md").write_text("job 003's edits\n")
code, out = run(repo, "start-branch", "new-thing", "feat", "--carry")
assert code == 2 and "003-old:report" in json.loads(out)["why"], out
assert sh(repo, "git", "branch", "--show-current") == "main"

# carry onto a file that differs on origin/development: git refuses; `why` is one string, not a list
repo = setup()
(repo / "dev.txt").write_text("untracked here, tracked on development\n")
code, out = run(repo, "start-branch", "clash", "feat", "--carry")
assert code == 2 and isinstance(json.loads(out)["why"], str), out
assert sh(repo, "git", "branch", "--show-current") == "main"

# a branch that exists only on origin (never fetched here) still counts as taken
repo = setup()
other = repo.parent / "other"
sh(repo.parent, "git", "clone", "-q", str(repo.parent / "origin.git"), str(other))
sh(other, "git", "push", "-q", "origin", "origin/development:refs/heads/feat/remote-only")
code, out = run(repo, "start-branch", "remote-only", "feat")
assert code == 0 and json.loads(out)["branch"] == "feat/remote-only-2", out

# fetch fails (offline, auth): stop instead of branching from a stale origin/development
repo = setup()
sh(repo, "git", "fetch", "-q", "origin")
sh(repo, "git", "remote", "set-url", "origin", str(repo.parent / "gone.git"))
code, out = run(repo, "start-branch", "offline", "feat")
assert code == 2 and "fetch" in json.loads(out)["why"], out
assert sh(repo, "git", "branch", "--show-current") == "main"

# no remote at all
repo = setup()
sh(repo, "git", "remote", "remove", "origin")
assert run(repo, "start-branch", "x", "feat")[0] == 2

# never main: a base other than development is refused by start-branch, job-new and `base`
repo = setup(base="main")
assert run(repo, "start-branch", "x", "feat")[0] == 2
assert run(repo, "job-new", "x", "X", "feat/x")[0] == 2
code, out = run(repo, "base")
assert code == 2 and "development" in out, out

# development missing on origin: stop, never create it
repo = setup(with_dev=False)
code, out = run(repo, "start-branch", "x", "feat")
assert code == 2 and "origin/development" in out, out
assert sh(repo, "git", "branch", "--show-current") == "main"

# `base` prints development when set right
repo = setup()
code, out = run(repo, "base")
assert code == 0 and json.loads(out)["base"] == "development", out

print("test_branch: ok")
