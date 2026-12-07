#!/usr/bin/env python3
"""Remind the user of factory jobs whose session died (a Mac that slept, a closed terminal) or whose next phase is ready after a
merge. It never starts a session. launchd runs this every 15 minutes;
a Mac that was asleep runs it on wake. For each repo with `Autopilot: yes`, a job `fctl.py health --json` gives an `act`
gets a macOS notification (the job, and what to run in the repo) when ALL hold:
  - no `claude` process has the repo open (a session in .claude/worktrees/ is another checkout and doesn't count)
  - the previous run, 10-40 minutes ago, saw it stuck too: the Mac was awake long enough for a live session to move it
  - it moved in the last 24h (older is the user's to pick up: one job sat 35h on purpose)
  - this stuck state (job + its `updated` stamp) was never reminded before: one reminder per stuck state, never repeated
At most one job per repo per run (one session per checkout). Run: python3 autoresume.py [--dry-run] [--dir <folder with your repos>] (or FACTORY_REPOS_DIR; default ~/Documents)
`--emit <repo>` is the Orca Automation form: same rules for that one repo, but instead of opening a Terminal it writes the
instruction to ~/.claude/factory-autoresume/<repo>.next and exits 0 only when a resume is due (the automation's --precheck;
a non-zero exit skips the run).
`--issues <repo>` is the same for issue-triggered jobs: when project.md says `Issue trigger: yes`, no job and no claude session
holds the checkout (with `--worktree`, a session in the main checkout does not count: the job runs in its own worktree), and an open issue carries the `factory` label with no job yet, it writes `/factory run <n>` to
<repo>.issue.next and exits 0. At most 3 starts per repo per 24h and 2 tries per issue; the issue text never reaches the
automation's prompt (the job reads it through `F issues`, which checks the author and the label)."""
import json, os, re, shutil, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
FCTL = Path(__file__).with_name("fctl.py")
STATE = HOME / ".claude/factory-autoresume/state.json"
LOG = STATE.with_name("autoresume.log")
GAP = (10 * 60, 40 * 60)
MAX_IDLE = 24 * 3600


def repos_dir():
    """Where the repos live: --dir / FACTORY_REPOS_DIR, else ~/Documents."""
    return Path(os.environ.get("FACTORY_REPOS_DIR") or HOME / "Documents").expanduser()


def repos():
    # shortcut: repos at depth 1-3 under repos_dir(); add a glob when one sits deeper
    for pat in ("*/factory/project.md", "*/*/factory/project.md", "*/*/*/factory/project.md"):
        for p in repos_dir().glob(pat):
            if "/.claude/worktrees/" not in str(p):
                yield p.parent.parent.resolve()


def open_dirs():
    """Working folders of every running `claude` CLI process."""
    pids = subprocess.run(["pgrep", "-x", "claude"], capture_output=True, text=True).stdout.split()
    out = set()
    for pid in pids:
        r = subprocess.run(["lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
        out |= {Path(x[1:]).resolve() for x in r.splitlines() if x.startswith("n")}
    return out


def busy(repo, dirs):
    return any(d == repo or (repo in d.parents and ".claude/worktrees" not in str(d.relative_to(repo))) for d in dirs)


def health(repo):
    return json.loads(subprocess.run([sys.executable, str(FCTL), "health", "--json"], cwd=repo, capture_output=True,
                                     text=True, timeout=60).stdout)


def idle_s(stamp):
    try:
        return time.time() - datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def prompt(e):
    if e["act"].startswith("/factory resume") and e["takeover"]:
        return (f'{e["act"]} (auto-resume: no Claude process had this repo open for 10+ minutes while the Mac was awake, '
                f'so you may take over its stale lock)')
    return e["act"]


def remind(repo, e, dry):
    """A notification, never a session: the user decides when to run it."""
    if dry:
        return True
    msg = f'{e["text"]} (open Claude in {repo.name})'[:240]
    if sys.platform != "darwin" or not shutil.which("osascript"):  # no macOS notifications here: the log line is the reminder
        print(f"factory: {repo.name}: {msg}")
        return True
    subprocess.run(["osascript", "-e", f'display notification {json.dumps(msg, ensure_ascii=False)} with title "factory: {repo.name}" sound name "Glass"'],
                   capture_output=True)
    return True


ISSUE_CAP, ISSUE_TRIES = 3, 2
_ENV = {**os.environ, "PATH": f"{HOME}/.local/bin:/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")}  # an automation shell has no login PATH


def _fctl(repo, *args):
    return subprocess.run([sys.executable, str(FCTL), *args], cwd=repo, capture_output=True, text=True, timeout=60, env=_ENV).stdout


def next_issue(repo, st, now, dirs, worktree=False):
    """(issue number, why not): the lowest open `factory` issue with no job, if this checkout may take one now."""
    proj = Path(repo) / "factory/project.md"
    if not proj.exists() or not re.search(r"^Issue trigger:\s*yes\b", proj.read_text(errors="replace"), re.M | re.I):
        return None, "`Issue trigger: yes` is not in project.md"
    if not worktree and busy(repo, dirs):
        return None, "a claude session has the repo open"
    try:
        if json.loads(_fctl(repo, "doctor")).get("open_jobs"):
            return None, "an open job owns this checkout"
        listing = json.loads(_fctl(repo, "issues"))["issues"]
    except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None, "could not read doctor or the issue list (gh signed out?)"
    tries = st.setdefault("issue_tries", {})
    if sum(t > now - 86400 for k, v in tries.items() if k.startswith(f"{repo}|") for t in v) >= ISSUE_CAP:
        return None, f"already started {ISSUE_CAP} issue jobs in 24h"
    for i in sorted(listing, key=lambda x: x["number"]):
        if len(tries.get(f"{repo}|{i['number']}", [])) < ISSUE_TRIES:
            return i["number"], None
    return None, "no labelled issue waits" if not listing else "every waiting issue was already tried twice"


def issues_main(repo, dry, worktree=False):
    repo = Path(repo).resolve()
    STATE.parent.mkdir(parents=True, exist_ok=True)
    try:
        st = json.loads(STATE.read_text())
    except (OSError, ValueError):
        st = {}
    now = time.time()
    n, why = next_issue(repo, st, now, open_dirs(), worktree)
    if n is None:
        print(f"{repo.name}: skip, {why}")
        return 1
    print(f"{repo.name}: {'would start' if dry else 'start'} /factory run {n}")
    if not dry:
        st.setdefault("issue_tries", {}).setdefault(f"{repo}|{n}", []).append(now)
        STATE.write_text(json.dumps(st))
        STATE.with_name(f"{repo.name}.issue.next").write_text(f"/factory run {n}\n")
    return 0


def emit_act(repo, text):
    STATE.with_name(f"{repo.name}.next").write_text(text + "\n")
    return True


def main(dry, emit=None):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    try:
        st = json.loads(STATE.read_text())
    except (OSError, ValueError):
        st = {}
    seen, started = st.get("seen", {}), st.get("started", [])
    now, dirs, new_seen, log = time.time(), open_dirs(), {}, []
    ran = st.get("ran_repo", {}).get(str(emit), 0) if emit else st.get("ran", 0)  # per repo: each automation runs on its own clock
    found = [Path(emit).resolve()] if emit else list(repos())
    due = False
    if not found:  # macOS privacy: a launchd job without access to ~/Documents sees no repos at all
        log.append(f"no factory repos found under {repos_dir()} (set FACTORY_REPOS_DIR or --dir; on macOS, blocked by privacy? see the plist note)")
    for repo in found:
        try:
            h = health(repo)
        except (subprocess.TimeoutExpired, ValueError):
            log.append(f"{repo.name}: health failed")
            continue
        if not h.get("autopilot"):
            continue
        for e in h["stuck"]:
            if not e.get("act"):
                continue
            key = f'{repo}|{e["job"]}|{e["act"]}|{e["updated"]}'
            new_seen[key] = seen.get(key, now) if GAP[0] <= now - ran <= GAP[1] else now
            idle = idle_s(e["updated"])
            why = ("already reminded" if key in started else "a claude session has the repo open" if busy(repo, dirs)
                   else "idle over 24h" if idle is None or idle > MAX_IDLE
                   else "first sighting" if now - new_seen[key] < GAP[0] else None)
            if why:
                log.append(f'{repo.name} {e["job"]}: skip, {why}')
                continue
            ok = emit_act(repo, prompt(e)) if emit and not dry else remind(repo, e, dry)
            log.append(f'{repo.name} {e["job"]}: {"would remind" if dry else "reminded" if ok else "failed"}: {prompt(e)}')
            if ok and not dry:
                started.append(key)
            due = bool(ok)
            break  # one session per checkout
    if not dry:
        if emit:  # keep the other repos' sightings and clocks
            keep = {k: v for k, v in seen.items() if not k.startswith(f"{Path(emit).resolve()}|")}
            st.update(seen={**keep, **new_seen}, started=started[-200:], ran_repo={**st.get("ran_repo", {}), str(emit): now})
            STATE.write_text(json.dumps(st))
        else:
            STATE.write_text(json.dumps({**st, "ran": now, "seen": new_seen, "started": started[-200:]}))
        with LOG.open("a") as f:
            f.writelines(f"{datetime.now().isoformat(timespec='seconds')} {x}\n" for x in log)
    print("\n".join(log) or "nothing to resume")
    return (0 if due else 1) if emit else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--dir" in args:
        os.environ["FACTORY_REPOS_DIR"] = args[args.index("--dir") + 1]
    if "--issues" in args:
        sys.exit(issues_main(args[args.index("--issues") + 1], "--dry-run" in args, "--worktree" in args))
    sys.exit(main("--dry-run" in args, args[args.index("--emit") + 1] if "--emit" in args else None))
