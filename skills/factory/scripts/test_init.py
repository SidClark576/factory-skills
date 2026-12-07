#!/usr/bin/env python3
"""`F init` / scripts/init.py: machine setup (agents, F/fclaude/fjob wrappers, tool probe) and repo bootstrap (factory/,
project.md detection, .gitignore, doctor), each idempotent and never overwriting the user's own files without --force.
Also the fctl.py pieces init leans on (slopcheck lookup, doctor's no-mistakes test regex, slopgate, fjob without Orca), and
break-it checks: each mutation of init.py must make this suite fail.
Run: python3 test_init.py"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
TMP = Path(tempfile.mkdtemp(prefix="factory-init-")).resolve()


def sh(*a, cwd, env=None):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True, env=env)


def make_skill(dest, init_src=None):
    """A throwaway skill folder: this skill's scripts + launch, two bundled agents, optionally a mutated init.py."""
    (dest / "scripts").mkdir(parents=True)
    for f in ("fctl.py", "init.py", "fjob", "gates.py"):
        if (HERE / f).exists():
            shutil.copy2(HERE / f, dest / "scripts" / f)
    shutil.copytree(SKILL / "launch", dest / "launch")
    (dest / "agents").mkdir()
    for r in ("builder", "code"):
        (dest / "agents" / f"factory-{r}.md").write_text(f"---\nname: factory-{r}\n---\n{r} v1\n")
    if init_src is not None:
        (dest / "scripts/init.py").write_text(init_src)
    return dest


def suite(skill, tag):
    """Every check, against the skill folder `skill`. Raises AssertionError on the first failure."""
    base = TMP / tag
    home, fakebin, stubs = base / "home", base / "bin", base / "stubs"
    for d in (home, fakebin, stubs):
        d.mkdir(parents=True)
    os.symlink(sys.executable, fakebin / "python3")
    os.symlink(shutil.which("git"), fakebin / "git")
    for t in ("claude", "no-mistakes", "slopcheck", "trail"):  # stubs, put on PATH only when a case needs them
        (stubs / t).write_text("#!/bin/sh\nexit 0\n"); (stubs / t).chmod(0o755)
    (fakebin / "claude").symlink_to(stubs / "claude")
    PATH = f"{fakebin}:/usr/bin:/bin"  # no no-mistakes, orca, trail, slopcheck, gh
    env = {"HOME": str(home), "PATH": PATH, "LANG": "C.UTF-8"}
    INIT = str(skill / "scripts/init.py")

    def init(*a, cwd=base, extra_path=()):
        e = {**env, "PATH": ":".join([*map(str, extra_path), PATH])}
        p = sh(sys.executable, INIT, *a, cwd=cwd, env=e)
        return p.returncode, p.stdout, p.stderr

    def initj(*a, **k):
        rc, out, err = init(*a, "--json", **k)
        assert out.strip().startswith("{"), (rc, out, err)
        return rc, json.loads(out)

    def repo(name, files):
        r = base / name; r.mkdir()
        for path, text in files.items():
            (r / path).parent.mkdir(parents=True, exist_ok=True); (r / path).write_text(text)
        for c in (["init", "-q", "-b", "development"], ["config", "user.email", "t@t"], ["config", "user.name", "t"],
                  ["add", "-A"], ["commit", "-qm", "base", "--allow-empty"]):
            assert sh("git", *c, cwd=r).returncode == 0
        return r

    def proj(r):
        return (r / "factory/project.md").read_text()

    # ---- machine: wrappers, agents, probe ----
    rc, j = initj("--machine-only")
    m = j["machine"]
    assert rc == 0, j
    assert m["wrappers"] == {"F": "installed", "fclaude": "installed", "fjob": "installed"}, m["wrappers"]
    assert m["agents"] == {"factory-builder.md": "installed", "factory-code.md": "installed"}, m["agents"]
    assert (home / ".claude/agents/factory-builder.md").read_text().endswith("builder v1\n")
    for w in ("F", "fclaude", "fjob"):
        assert os.access(home / ".local/bin" / w, os.X_OK), w
    assert str(skill) in (home / ".local/bin/F").read_text() and "launch/settings.json" in (home / ".local/bin/fclaude").read_text()
    assert m["path_hint"] and "$HOME/.local/bin" in m["path_hint"], m["path_hint"]
    p = sh(str(home / ".local/bin/F"), "now", cwd=base, env=env)                      # the wrapper really runs fctl.py
    assert p.returncode == 0 and p.stdout.startswith("20"), p.stdout + p.stderr
    tools = m["tools"]
    assert all(tools["required"][t]["found"] for t in ("python3", "git", "claude")), tools["required"]
    for t in ("no-mistakes", "trail", "slopcheck", "gh"):
        assert not tools["optional"][t]["found"] and tools["optional"][t]["fallback"], t
    rc, j = initj("--machine-only")                                                   # idempotent
    assert set(j["machine"]["wrappers"].values()) == {"unchanged"} and set(j["machine"]["agents"].values()) == {"unchanged"}, j["machine"]
    rc, j = initj("--machine-only", extra_path=[home / ".local/bin"])
    assert j["machine"]["path_hint"] is None                                         # on PATH: no hint
    # bundled agent changed upstream: the untouched copy is updated; a user-edited copy is never overwritten without --force
    (skill / "agents/factory-builder.md").write_text("---\nname: factory-builder\n---\nbuilder v2\n")
    (home / ".claude/agents/factory-code.md").write_text("my own code reviewer\n")
    (skill / "agents/factory-code.md").write_text("---\nname: factory-code\n---\ncode v2\n")
    rc, j = initj("--machine-only")
    assert j["machine"]["agents"]["factory-builder.md"] == "updated", j["machine"]["agents"]
    assert j["machine"]["agents"]["factory-code.md"].startswith("skipped (customized"), j["machine"]["agents"]
    assert (home / ".claude/agents/factory-code.md").read_text() == "my own code reviewer\n"
    rc, j = initj("--machine-only", "--force")
    assert j["machine"]["agents"]["factory-code.md"].startswith("replaced (backup"), j["machine"]["agents"]
    assert (home / ".claude/agents/factory-code.md").read_text().endswith("code v2\n")
    assert [b.read_text() for b in (home / ".claude/agents").glob("factory-code.md.bak-*")] == ["my own code reviewer\n"]
    # wrappers: a foreign file is left alone, a hand-made wrapper that already runs this skill counts as unchanged
    (home / ".local/bin/fclaude").write_text("#!/bin/sh\nexec my-claude \"$@\"\n")
    (home / ".local/bin/F").write_text(f'#!/bin/sh\nexec python3 "$HOME/{(skill / "scripts/fctl.py").relative_to(home)}" "$@"\n'
                                       if skill.is_relative_to(home) else f'#!/bin/sh\nexec python3 "{skill}/scripts/fctl.py" "$@"\n')
    rc, j = initj("--machine-only")
    assert j["machine"]["wrappers"]["fclaude"].startswith("skipped (not made by factory init"), j["machine"]["wrappers"]
    assert j["machine"]["wrappers"]["F"].startswith("unchanged"), j["machine"]["wrappers"]
    assert "my-claude" in (home / ".local/bin/fclaude").read_text()
    rc, j = initj("--machine-only", "--force")
    assert j["machine"]["wrappers"]["fclaude"].startswith("replaced (backup"), j["machine"]["wrappers"]
    assert list((home / ".local/bin").glob("fclaude.bak-*"))
    # a missing required tool: exit 1, named
    e2 = {**env, "PATH": f"{base / 'noclaude'}:/usr/bin:/bin"}
    (base / "noclaude").mkdir(); os.symlink(sys.executable, base / "noclaude/python3"); os.symlink(shutil.which("git"), base / "noclaude/git")
    p = sh(sys.executable, INIT, "--machine-only", "--json", cwd=base, env=e2)
    assert p.returncode == 1 and json.loads(p.stdout)["machine"]["missing_required"] == ["claude"], p.stdout

    # ---- project: Node (TypeScript, pnpm), fresh machine fallbacks, idempotency ----
    node = repo("node", {"package.json": json.dumps({"scripts": {"lint": "eslint .", "typecheck": "tsc --noEmit", "test": "vitest run",
                                                                 "build": "next build", "dev": "next dev"},
                                                     "dependencies": {"next": "1", "react": "1", "stripe": "1"}, "devDependencies": {"typescript": "5"}}),
                         "pnpm-lock.yaml": "x\n", "tsconfig.json": "{}\n", "app/page.tsx": "x\n", "supabase/config.toml": "x\n",
                         "supabase/migrations/1.sql": "x\n", "AGENTS.md": "x\n", ".gitignore": "node_modules"})   # no trailing newline
    rc, out, err = init(cwd=node)
    assert rc == 0, out + err
    t = proj(node)
    for line in ("Language / framework: TypeScript (Next.js, React)", "Package manager: pnpm", "Install command: pnpm install --frozen-lockfile",
                 "Dev server: pnpm dev --port <port>", "Check command: lint: pnpm lint · typecheck: pnpm typecheck · test: pnpm test · build: pnpm build",
                 "Base branch: development", "Read first: AGENTS.md", "Has UI: yes; app/**", "Test login: none", "Job budget: 15M",
                 "Slopcheck: no", "no-mistakes: declined", "Auth for local checks: local", "## Stack checklist", "RLS on every tenant table"):
        assert line in t, (line, t)
    assert "supabase/migrations/**" in t and "pnpm-lock.yaml" in t and "payments" in t and "Code navigation" not in t, t
    assert json.loads((node / "factory/board.json").read_text()) == {"jobs": []}
    for f, head in (("backlog.md", "# Backlog\n"), ("lessons.md", "# Lessons\n"), ("escaped.md", "# Escaped bugs\n")):
        assert (node / "factory" / f).read_text() == head
    assert (node / "factory/jobs").is_dir()
    gi = (node / ".gitignore").read_text()
    assert gi.startswith("node_modules\n") and gi.count("/factory/") == 1 and ".claude/settings.local.json" in gi, gi
    p = sh(sys.executable, str(skill / "scripts/fctl.py"), "doctor", cwd=node, env=env)
    d = json.loads(p.stdout)
    assert p.returncode == 0 and d["problems"] == [] and d["missing_fields"] == [], d
    (node / "factory/backlog.md").write_text("# Backlog\n- Should: export\n"); (node / "factory/project.md").write_text(t + "Autopilot: yes\n")
    rc, j = initj(cwd=node)                                                            # second run changes nothing
    pj = j["project"]
    assert pj["files"]["backlog.md"] == "kept" and pj["files"]["project.md"].startswith("kept"), pj["files"]
    assert (node / "factory/backlog.md").read_text() == "# Backlog\n- Should: export\n" and proj(node).endswith("Autopilot: yes\n")
    assert (node / ".gitignore").read_text() == gi and pj["gitignore"].startswith("already"), pj
    assert pj["doctor"]["problems"] == [] and rc == 0, pj
    rc, j = initj("--project-only", "--force", cwd=node)                              # --force rewrites project.md, keeping a backup
    assert j["project"]["files"]["project.md"].startswith("rewritten (backup") and "machine" not in j, j
    assert list((node / "factory").glob("project.md.bak-*")) and "Autopilot" not in proj(node)
    assert (node / "factory/backlog.md").read_text() == "# Backlog\n- Should: export\n"  # --force never touches the backlog

    # ---- tools present: slopcheck (TS) -> yes, trail -> Code navigation, no-mistakes -> not declined ----
    node2 = repo("node2", {"package.json": json.dumps({"scripts": {"test": "jest"}, "devDependencies": {"typescript": "5"}}),
                           "package-lock.json": "{}\n"})
    rc, out, err = init("--project-only", cwd=node2, extra_path=[stubs])
    t = proj(node2)
    assert "Slopcheck: yes" in t and "Code navigation: trail" in t and "no-mistakes: declined" not in t and "Install command: npm ci" in t, t
    assert "Check command: test: npm test" in t and "Has UI: no" in t, t
    p = sh(sys.executable, str(skill / "scripts/fctl.py"), "doctor", cwd=node2, env={**env, "PATH": f"{stubs}:{PATH}"})
    probs = json.loads(p.stdout)["problems"]
    assert not any("Slopcheck" in x for x in probs) and any("no-mistakes remote missing" in x for x in probs), probs
    p = sh(sys.executable, str(skill / "scripts/fctl.py"), "doctor", cwd=node2, env=env)  # slopcheck gone again: doctor says so
    assert any("Slopcheck: yes" in x for x in json.loads(p.stdout)["problems"]), p.stdout
    # an existing no-mistakes remote: never declined, even without the CLI
    node3 = repo("node3", {"package.json": "{}\n"})
    sh("git", "remote", "add", "no-mistakes", str(base / "nm.git"), cwd=node3)
    init("--project-only", cwd=node3)
    assert "no-mistakes: declined" not in proj(node3) and "Slopcheck: no" in proj(node3)

    # ---- Python and Go ----
    py = repo("py", {"pyproject.toml": "[project]\nname='x'\n[tool.ruff]\n[tool.pytest.ini_options]\n", "uv.lock": "x\n", "manage.py": "x\n"})
    rc, out, err = init("--project-only", cwd=py)
    t = proj(py)
    for line in ("Language / framework: Python", "Package manager: uv", "Install command: uv sync",
                 "Check command: lint: uv run ruff check . · test: uv run pytest", "Dev server: uv run python manage.py runserver <port>",
                 "Slopcheck: no", "Escalate paths: .env*, .github/**, uv.lock"):
        assert line in t, (line, t)
    req = repo("req", {"requirements.txt": "flask\n", "package.json.txt": "x"})
    init("--project-only", cwd=req)
    assert "Install command: pip install -r requirements.txt" in proj(req), proj(req)
    evil = repo("evil", {"package.json": json.dumps({"packageManager": "rm -rf ~;x@1", "scripts": {"test": "jest"}})})
    init("--project-only", cwd=evil)
    assert "rm -rf" not in proj(evil) and "Package manager: npm" in proj(evil), proj(evil)  # repo text never becomes a command
    go = repo("go", {"go.mod": "module x\n", "main.go": "package main\n"})
    init("--project-only", cwd=go)
    t = proj(go)
    assert "Language / framework: Go" in t and "Check command: lint: go vet ./... · test: go test ./... · build: go build ./..." in t, t
    assert json.loads(sh(sys.executable, str(skill / "scripts/fctl.py"), "doctor", cwd=go, env=env).stdout)["problems"] == []

    # ---- tracked factory files, missing origin/development, outside a repo, --project-agents ----
    tr = repo("tracked", {"factory/old.md": "x\n"})
    rc, j = initj("--project-only", cwd=tr)
    notes = " ".join(j["project"]["notes"])
    assert "git rm -r --cached factory" in notes and "origin/development" in notes, notes
    assert rc == 1 and any("tracked" in x for x in j["project"]["doctor"]["problems"]), j["project"]["doctor"]
    out_dir = base / "plain"; out_dir.mkdir()
    rc, j = initj(cwd=out_dir)
    assert "not inside a git repo" in j["skipped_project"] and "machine" in j, j
    rc, out, err = init("--project-only", cwd=out_dir)
    assert rc == 2 and "not inside a git repo" in err, (rc, err)
    pa = repo("pa", {"package.json": "{}\n"})
    rc, j = initj("--project-agents", cwd=pa)
    assert set(j["machine"]["agents"].values()) == {"installed"} and (pa / ".claude/agents/factory-builder.md").exists(), j["machine"]
    sys.path.insert(0, str(skill / "scripts"))
    p = sh(sys.executable, "-c", "import fctl; print(fctl._agents_dir())", cwd=pa, env={**env, "PYTHONPATH": str(skill / "scripts")})
    assert p.stdout.strip() == ".claude/agents", p.stdout + p.stderr                  # fctl reads the project's agents first
    return True


def fctl_checks():
    """fctl.py changes init relies on, against this skill's own fctl.py."""
    base = TMP / "fctl"; base.mkdir()
    env = {"HOME": str(base / "home"), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
    r = base / "r"; r.mkdir()
    for c in (["init", "-q", "-b", "development"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        sh("git", *c, cwd=r)
    (r / ".gitignore").write_text("/factory/\n"); (r / "package.json").write_text("{}\n")
    sh("git", "add", "-A", cwd=r); sh("git", "commit", "-qm", "b", cwd=r)
    sh("git", "remote", "add", "no-mistakes", str(base / "x.git"), cwd=r)
    (r / "factory/jobs").mkdir(parents=True); (r / "factory/board.json").write_text('{"jobs": []}')
    F = lambda *a: sh(sys.executable, str(HERE / "fctl.py"), *a, cwd=r, env=env)
    for cmd, warn in (("pnpm test", True), ("yarn test", True), ("bun test", True), ("npm test", True),
                      ("pnpm install --frozen-lockfile && pnpm test", False), ("npm ci && npm test", False)):
        (r / ".no-mistakes.yaml").write_text(f"commands:\n  test: {cmd}\n")
        w = json.loads(F("doctor").stdout).get("warnings", [])
        assert any("no lockfile install" in x for x in w) == warn, (cmd, w)
    # slopgate with no slopcheck anywhere: a clear ERROR, not a shell "command not found"
    (r / "factory/board.json").write_text(json.dumps({"jobs": [{"id": "001-x", "stage": "review", "rounds": [{"n": 1}, {"n": 2}]}]}))
    (r / "factory/jobs/001-x/slopcheck").mkdir(parents=True); (r / "factory/jobs/001-x/slopcheck/r.json").write_text("{}")
    p = F("slopgate", "001-x")
    assert p.returncode == 2 and "not installed" in p.stdout, p.stdout
    # F init is wired: --help reaches init.py's parser
    p = F("init", "--help")
    assert p.returncode == 0 and "--machine-only" in p.stdout, p.stdout + p.stderr
    # fjob with no Orca CLI anywhere: one clear line, exit 1
    fj = base / "fjob"; fj.write_text((HERE / "fjob").read_text().replace("/Applications/Orca.app", str(base / "NoOrca.app")))
    p = sh("bash", str(fj), "x", cwd=r, env=env)
    assert p.returncode == 1 and "Orca CLI (orca) is not installed" in p.stderr and "No such file" not in p.stderr, p.stderr


MUTATIONS = [  # (what the mutation breaks, old, new): each must make suite() fail
    ("customized agent overwritten", "        elif force:\n            bak = d.with_name", "        elif True:\n            bak = d.with_name"),
    ("existing board/backlog rewritten", "        if not p.exists():\n            p.write_text(text)", "        if True:\n            p.write_text(text)"),
    ("no-mistakes declined while installed", 'nm_declined = not shutil.which("no-mistakes") and', "nm_declined ="),
    ("Slopcheck yes without slopcheck", 'slop = "yes" if d["ts"] and fctl._slop_cmd() else "no"', 'slop = "yes" if d["ts"] else "no"'),
    (".gitignore lines added twice", "    if need:\n        gi = root", "    if True:\n        gi = root"),
    ("foreign wrapper overwritten", "            if MARK in old:", "            if True:"),
    ("project.md rewritten without --force", "if proj.exists() and not force:", "if False:"),
]

if __name__ == "__main__":
    suite(make_skill(TMP / "skill"), "real")
    fctl_checks()
    src = (HERE / "init.py").read_text()
    for name, old, new in MUTATIONS:
        assert src.count(old) == 1, f"mutation anchor gone: {name}"
        try:
            suite(make_skill(TMP / f"skill-{len(name)}-{abs(hash(name))}", src.replace(old, new)), f"mut-{abs(hash(name))}")
        except Exception:  # any failure counts as caught
            continue
        raise SystemExit(f"break-it: the suite did not catch the mutation '{name}'")
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"test_init ok ({len(MUTATIONS)} mutations caught)")
