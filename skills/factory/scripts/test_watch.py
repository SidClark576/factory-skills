#!/usr/bin/env python3
import os, subprocess, sys, tempfile, time
from pathlib import Path

F = str(Path(__file__).with_name("fctl.py"))


def case(orca_exit):
    root = Path(tempfile.mkdtemp(prefix="factory-watch-")).resolve()
    (root / "factory/jobs/001-x").mkdir(parents=True)
    fake = root / "bin"
    fake.mkdir()
    log = root / "calls.log"
    for name, code in (("open", "0"), ("orca", orca_exit or "0")):
        (fake / name).write_text(f'#!/bin/bash\nprintf "%s|" {name} "$@" >> "{log}"; echo >> "{log}"\nexit {code}\n')
        (fake / name).chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("ORCA_")}
    env["PATH"] = f"{fake}:{env['PATH']}"
    if orca_exit is not None:
        env["ORCA_CLI_COMMAND"] = str(fake / "orca")
    p = subprocess.run([sys.executable, F, "watch", "001-x"], cwd=root, env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    script = root / "factory/jobs/001-x/watch.command"
    assert script.is_file()
    return [l.split("|")[:-1] for l in log.read_text().splitlines()], p.stdout, root, script


def tail(script):
    return ["--title", "ship 001-x", "--command", f"bash {script} orca", "--keep-open"]


calls, out, root, script = case("0")
assert calls == [["orca", "terminal", "create", "--worktree", f"path:{root}", *tail(script)]], calls
assert "Orca terminal tab" in out, out

calls, out, root, script = case('$([ "$3" = --worktree ] && echo 1 || echo 0)')
assert calls == [["orca", "terminal", "create", "--worktree", f"path:{root}", *tail(script)],
                 ["orca", "terminal", "create", *tail(script)]], calls
assert "Orca terminal tab" in out, out

calls, out, root, script = case("1")
assert [c[:3] for c in calls] == [["orca", "terminal", "create"]] * 2 + [["open", "-a", "Terminal"]], calls
assert calls[2] == ["open", "-a", "Terminal", str(script)], calls
assert "Terminal window" in out, out

calls, out, root, script = case(None)
assert calls == [["open", "-a", "Terminal", str(script)]], calls
assert "Terminal window" in out, out


def end(*arg):
    fake = root / "bin"
    (fake / "no-mistakes").write_text('#!/bin/bash\nprintf \'active_run:\\n  id: "r1"\\nruns:\\n  "r1",x,completed\\n\'\n')
    (fake / "osascript").write_text(f'#!/bin/bash\necho called > "{root}/osascript.log"\n')
    for name in ("no-mistakes", "osascript"):
        (fake / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}", "HOME": str(root)}
    p = subprocess.run(["bash", str(script), *arg], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    assert p.returncode == 0, p.stdout + p.stderr
    time.sleep(4)
    return p.stdout, (root / "osascript.log").exists()


out, closed = end("orca")
assert "run ended: completed" in out and not closed, (out, closed)
out, closed = end()
assert "run ended" not in out and closed, (out, closed)
print("test_watch: ok")
