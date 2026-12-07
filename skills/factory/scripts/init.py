#!/usr/bin/env python3
"""/factory init: one-time machine setup plus a repo's factory/ bootstrap. Idempotent; stdlib only.

  init.py [--machine-only | --project-only] [--project-agents] [--force] [--json]

Machine: copies the bundled factory-*.md agents (<skill>/agents/) to ~/.claude/agents (or .claude/agents with
--project-agents), writes the F, fclaude and fjob wrappers to ~/.local/bin, and probes the tools the factory uses.
Project (inside a git repo): factory/ (jobs/, board.json, backlog.md, lessons.md, escaped.md), factory/project.md
detected from the repo's manifests, the /factory/ .gitignore line, then `F doctor`.
Never overwrites a file the user changed unless --force, and then keeps a .bak-<time> copy next to it.
"""
import argparse, hashlib, json, os, shlex, shutil, subprocess, sys, time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import fctl  # noqa: E402  (shared helpers: _slop_cmd, doctor)

MARK = "# factory-managed (factory init)"
MANIFEST = ".factory-init.json"  # sha256 of each agent file init installed: a changed hash = the user edited it
REQUIRED = {"python3": "runs F (fctl.py)", "git": "branches, snapshots and patches", "claude": "Claude Code runs /factory"}
OPTIONAL = {
    "gh": ("GitHub issues (/factory run) and PR state", "no /factory run; ship still commits and pushes"),
    "no-mistakes": ("the ship pipeline (review, tests, push, PR)", "project.md `no-mistakes: declined`: /factory ship commits only"),
    "orca": ("fjob (a job in its own Orca worktree) and Orca workers", "run /factory in a claude session; F wt for a second checkout"),
    "trail": ("code navigation for agents (Code navigation:)", "agents use grep"),
    "slopcheck": ("the erosion gate (Slopcheck: yes)", "`Slopcheck: no`: the gate is skipped"),
    "agent-browser": ("UI checks in a real browser", "UI acceptance checks become hand checks"),
    "bun": ("runs bun projects and some slopcheck installs", "use the project's own package manager"),
}
GITIGNORE_HEAD = "# factory (local workflow state, never committed)"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def stamp():
    return time.strftime("%Y%m%d-%H%M%S")


def run(*a, cwd=None):
    try:
        return subprocess.run(a, cwd=cwd, capture_output=True, text=True)
    except OSError as e:
        return subprocess.CompletedProcess(a, 127, "", str(e))


# ---------- machine ----------

def install_agents(dest, force):
    src = sorted((SKILL / "agents").glob("factory-*.md"))
    if not src:
        return {"_": f"no bundled agents in {SKILL / 'agents'}: the agents already in {dest} are used"}
    dest.mkdir(parents=True, exist_ok=True)
    mpath = dest / MANIFEST
    try:
        manifest = json.loads(mpath.read_text())
    except (OSError, ValueError):
        manifest = {}
    out = {}
    for f in src:
        d, new = dest / f.name, f.read_bytes()
        if not d.exists():
            status = "installed"
        elif d.read_bytes() == new:
            status = "unchanged"
        elif manifest.get(f.name) == sha(d.read_bytes()):  # still the copy init wrote last time: safe to update
            status = "updated"
        elif force:
            bak = d.with_name(f"{d.name}.bak-{stamp()}")
            shutil.copy2(d, bak)
            status = f"replaced (backup {bak.name})"
        else:
            out[f.name] = "skipped (customized; --force replaces it, keeping a backup)"
            continue
        if status != "unchanged":
            d.write_bytes(new)
        manifest[f.name] = sha(new)
        out[f.name] = status
    mpath.write_text(json.dumps(manifest, indent=1) + "\n")
    return out


def wrappers():
    """name -> (the command, the file it runs); the path is shell-quoted, so a folder name with $ or spaces stays literal."""
    return {"F": ("exec python3", SKILL / "scripts/fctl.py"), "fclaude": ("exec claude --settings", SKILL / "launch/settings.json"),
            "fjob": ("exec bash", SKILL / "scripts/fjob")}


def install_wrappers(bindir, force):
    bindir.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, (cmd, target) in wrappers().items():
        p, text, target = bindir / name, f'#!/bin/sh\n{MARK}\n{cmd} {shlex.quote(str(target))} "$@"\n', str(target)
        if p.is_symlink() or p.exists():
            old = p.read_text(errors="replace") if p.is_file() else ""
            if old == text:
                out[name] = "unchanged"
                continue
            if MARK in old:
                status = "updated"
            elif target in old.replace("$HOME", str(Path.home())):  # a hand-made wrapper that already runs this skill
                out[name] = "unchanged (your own wrapper runs this skill)"
                continue
            elif force:
                bak = p.with_name(f"{name}.bak-{stamp()}")
                shutil.move(str(p), bak)
                status = f"replaced (backup {bak.name})"
            else:
                out[name] = "skipped (not made by factory init; --force replaces it, keeping a backup)"
                continue
            if p.is_symlink():
                p.unlink()
        else:
            status = "installed"
        p.write_text(text)
        p.chmod(0o755)
        out[name] = status
    on_path = str(bindir) in os.environ.get("PATH", "").split(os.pathsep)
    shown = str(bindir).replace(str(Path.home()), "$HOME", 1)
    return out, None if on_path else f'{bindir} is not on PATH: add  export PATH="{shown}:$PATH"  to your shell profile (~/.zshrc or ~/.bashrc)'


def probe():
    req = {t: {"found": shutil.which(t), "for": why} for t, why in REQUIRED.items()}
    opt = {t: {"found": shutil.which(t), "for": why, "fallback": fb} for t, (why, fb) in OPTIONAL.items()}
    if not opt["slopcheck"]["found"] and fctl.LOCAL_SLOPCHECK and fctl.LOCAL_SLOPCHECK.exists() and shutil.which("bun"):
        opt["slopcheck"]["found"] = f"bun {fctl.LOCAL_SLOPCHECK}"
    if not opt["orca"]["found"] and Path("/Applications/Orca.app/Contents/Resources/bin/orca").exists():
        opt["orca"]["found"] = "/Applications/Orca.app/Contents/Resources/bin/orca"
    return {"required": req, "optional": opt}


# ---------- project ----------

def _json(p):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {}


def _node(root):
    pkg = _json(root / "package.json")
    scripts, deps = pkg.get("scripts") or {}, {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    pm_field = str(pkg.get("packageManager") or "").split("@")[0]
    pm_field = pm_field if pm_field in ("npm", "pnpm", "yarn", "bun") else ""  # repo text never reaches a command unchecked
    lock = next((pm for f, pm in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun"),
                                  ("package-lock.json", "npm")) if (root / f).exists()), None)
    pm = lock or pm_field or "npm"
    install = {"npm": "npm ci" if lock else "npm install", "pnpm": "pnpm install --frozen-lockfile",
               "yarn": "yarn install --frozen-lockfile", "bun": "bun install --frozen-lockfile"}.get(pm, f"{pm} install")
    runp = {"npm": "npm run", "pnpm": "pnpm", "yarn": "yarn", "bun": "bun run"}.get(pm, f"{pm} run")
    parts = []
    for label, keys in (("lint", ("lint",)), ("typecheck", ("typecheck", "type-check", "check-types", "tsc")),
                        ("test", ("test", "test:unit")), ("build", ("build",))):
        k = next((k for k in keys if k in scripts), None)
        if k and not (k == "test" and "no test specified" in scripts[k]):
            parts.append(f"{label}: {'npm test' if pm == 'npm' and k == 'test' else f'{runp} {k}'}")
    dev = next((k for k in ("dev", "start") if k in scripts), None)
    ts = (root / "tsconfig.json").exists() or "typescript" in deps
    fw = [n for d, n in (("next", "Next.js"), ("react", "React"), ("vue", "Vue"), ("svelte", "Svelte"), ("@sveltejs/kit", "SvelteKit"),
                         ("astro", "Astro"), ("vite", "Vite"), ("express", "Express"), ("hono", "Hono"), ("expo", "Expo")) if d in deps]
    return {"lang": ("TypeScript" if ts else "JavaScript") + (f" ({', '.join(fw)})" if fw else ""), "pm": pm, "install": install,
            "dev": f"{runp} {dev} -- --port <port>" if dev and pm == "npm" else f"{runp} {dev} --port <port>" if dev else "none",
            "check": " · ".join(parts), "ts": ts, "deps": deps, "lockfile": next((f for f in ("pnpm-lock.yaml", "yarn.lock", "bun.lock",
            "bun.lockb", "package-lock.json") if (root / f).exists()), None),
            "checklist": (["TypeScript: no `any` or unchecked casts at trust boundaries; parse external data"] if ts else [])
            + (["React: effects only for syncing with outside systems; derived state not stored; stable keys"] if "react" in deps else [])}


def _python(root):
    text = (root / "pyproject.toml").read_text(errors="replace") if (root / "pyproject.toml").exists() else ""
    pm = "uv" if (root / "uv.lock").exists() else "poetry" if (root / "poetry.lock").exists() or "[tool.poetry]" in text else "pip"
    pre = {"uv": "uv run ", "poetry": "poetry run ", "pip": ""}[pm]
    parts = ([f"lint: {pre}ruff check ."] if "ruff" in text else []) + ([f"typecheck: {pre}mypy ."] if "mypy" in text else []) \
        + ([f"test: {pre}pytest"] if "pytest" in text or (root / "tests").is_dir() else [])
    dev = f"{pre}python manage.py runserver <port>" if (root / "manage.py").exists() else "none"
    pip = "pip install -e ." if text else "pip install -r requirements.txt"
    return {"lang": "Python", "pm": pm, "install": {"uv": "uv sync", "poetry": "poetry install", "pip": pip}[pm],
            "dev": dev, "check": " · ".join(parts), "lockfile": {"uv": "uv.lock", "poetry": "poetry.lock"}.get(pm),
            "checklist": ["Python: type hints on public functions; validate external input; no bare except"]}


def detect(root):
    if (root / "package.json").exists():
        s = _node(root)
    elif (root / "pyproject.toml").exists() or (root / "requirements.txt").exists():
        s = _python(root)
    elif (root / "go.mod").exists():
        s = {"lang": "Go", "pm": "go modules", "install": "go mod download", "dev": "none",
             "check": "lint: go vet ./... · test: go test ./... · build: go build ./...", "lockfile": "go.sum",
             "checklist": ["Go: every error checked or returned with context; no goroutine without a way to stop it"]}
    elif (root / "Cargo.toml").exists():
        s = {"lang": "Rust", "pm": "cargo", "install": "cargo fetch", "dev": "none",
             "check": "lint: cargo clippy -- -D warnings · test: cargo test · build: cargo build", "lockfile": "Cargo.lock",
             "checklist": ["Rust: no unwrap()/expect() on input from outside; errors carry context"]}
    else:
        s = {"lang": "(unverified: fill in)", "pm": "(unverified: fill in)", "install": "(unverified: fill in)", "dev": "none",
             "check": "", "lockfile": None, "checklist": []}
    s.setdefault("ts", False)
    s.setdefault("deps", {})
    sb, prisma = (root / "supabase").is_dir(), (root / "prisma").is_dir()
    ui = [d for d in ("app", "src/app", "src/components", "components", "pages", "src/pages", "src/routes", "public") if (root / d).is_dir()]
    if (root / "index.html").exists():
        ui.append("index.html")
    esc = [".env*", ".github/**"] + ([s["lockfile"]] if s.get("lockfile") else []) \
        + (["supabase/migrations/**"] if sb else []) + (["prisma/migrations/**"] if prisma else []) \
        + (["migrations/**"] if (root / "migrations").is_dir() else [])
    hot = [w for w, hit in (("auth and sessions", any((root / d).exists() for d in ("src/auth", "app/auth", "auth", "middleware.ts", "src/middleware.ts"))
                                                    or any(k in s["deps"] for k in ("next-auth", "@auth/core", "@clerk/nextjs", "@supabase/ssr", "lucia"))),
                            ("tenancy and RLS (supabase/)", sb),
                            ("public API routes", any((root / d).is_dir() for d in ("app/api", "src/app/api", "pages/api", "src/routes/api", "api"))),
                            ("payments", "stripe" in s["deps"]),
                            ("secrets in .env*", True)) if hit]
    db = ("Supabase Postgres; migrations and RLS in supabase/migrations" if sb else
          "Prisma; schema in prisma/schema.prisma" if prisma else "none")
    if sb and (fctl.HOME / "skills/supabase-postgres-best-practices/SKILL.md").exists():
        db += "; supabase-postgres-best-practices skill"
    auth = ("local (supabase start) (unverified: check the dev server env)" if (root / "supabase/config.toml").exists()
            else "hosted (unverified: check the dev server env)" if any(k in s["deps"] for k in ("next-auth", "@clerk/nextjs", "@supabase/supabase-js", "firebase"))
            else "none")
    read = [f for f in ("AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "ARCHITECTURE.md", "DESIGN.md", "README.md") if (root / f).exists()]
    checklist = s["checklist"] + (["Supabase/Postgres: RLS on every tenant table; tenant id from the session, never the request"] if sb else [])
    return {**s, "ui": ui, "esc": esc, "hot": hot, "db": db, "auth": auth, "read": read,
            "checklist": checklist or ["(add reviewer checks that lint and typecheck do not enforce)"]}


def project_md(root, d, remotes):
    slop = "yes" if d["ts"] and fctl._slop_cmd() else "no"
    nm_declined = not shutil.which("no-mistakes") and "no-mistakes" not in remotes
    lines = [
        "# Project profile",
        "<!-- written by /factory init; values marked (unverified) are guesses: check them. -->",
        f"Language / framework: {d['lang']}",
        f"Package manager: {d['pm']}",
        f"Install command: {d['install']}",
        f"Dev server: {d['dev']}",
        f"Check command: {d['check'] or '(unverified: fill in, e.g. lint: … · test: … · build: …)'}",
        "Base branch: development",
        f"Read first: {', '.join(d['read']) or 'none yet'}",
        "Conventions: (fill in 5-10 bullets: naming, imports, test location, styling tokens)",
        f"Security hotspots: {', '.join(d['hot'])}",
        f"Escalate paths: {', '.join(d['esc'])}",
        f"Database: {d['db']}",
        f"Has UI: {'yes; ' + ', '.join(p + ('/**' if not p.endswith('.html') else '') for p in d['ui']) if d['ui'] else 'no'}",
        f"Auth for local checks: {d['auth']}",
        "Test login: none",
        "Job budget: 15M",
        f"Slopcheck: {slop}",
    ]
    if nm_declined:
        lines.append("no-mistakes: declined")
    if shutil.which("trail"):
        lines.append('Code navigation: trail: trail ask "<task>" --source · trail grep · trail skeleton · trail callers')
    lines += ["", "## Stack checklist", *(f"  {c}" for c in d["checklist"])]
    return "\n".join(lines) + "\n", {"slopcheck": slop, "no_mistakes_declined": nm_declined}


def _ignored(root, path):
    return run("git", "check-ignore", "-q", "--no-index", path, cwd=root).returncode == 0


def bootstrap(root, force):
    out, notes = {"root": str(root)}, []
    fac = root / "factory"
    (fac / "jobs").mkdir(parents=True, exist_ok=True)
    files = {}
    for name, text in (("board.json", '{"jobs": []}\n'), ("backlog.md", "# Backlog\n"), ("lessons.md", "# Lessons\n"),
                       ("escaped.md", "# Escaped bugs\n")):
        p = fac / name
        files[name] = "kept" if p.exists() else "created"
        if not p.exists():
            p.write_text(text)
    remotes = run("git", "remote", cwd=root).stdout.split()
    proj, d = fac / "project.md", detect(root)
    text, facts = project_md(root, d, remotes)
    if proj.exists() and not force:
        files["project.md"] = "kept (--force rewrites it, keeping a backup)"
    else:
        if proj.exists():
            bak = proj.with_name(f"project.md.bak-{stamp()}")
            shutil.copy2(proj, bak)
            files["project.md"] = f"rewritten (backup {bak.name})"
        else:
            files["project.md"] = "created"
        proj.write_text(text)
        out.update(facts)
    out["files"] = files
    need = [x for x in ("/factory/", ".claude/settings.local.json")
            if not _ignored(root, "factory/board.json" if x == "/factory/" else x)]
    if need:
        gi = root / ".gitignore"
        old = gi.read_text() if gi.exists() else ""
        block = ("" if not old or old.endswith("\n") else "\n") + ("" if GITIGNORE_HEAD in old else f"\n{GITIGNORE_HEAD}\n") + "\n".join(need) + "\n"
        gi.write_text(old + block)
        out["gitignore"] = f"added {', '.join(need)}"
        notes.append("commit the .gitignore change on its own (chore: ignore factory/) before the first job")
    else:
        out["gitignore"] = "already ignores factory/"
    if tracked := run("git", "ls-files", "factory", cwd=root).stdout.split():
        notes.append(f"{len(tracked)} factory/ files are tracked in git: run `git rm -r --cached factory` and commit it with the .gitignore change")
    if run("git", "rev-parse", "--verify", "-q", "origin/development", cwd=root).returncode != 0:
        local = run("git", "rev-parse", "--verify", "-q", "development", cwd=root).returncode == 0
        notes.append("no origin/development yet: " + ("push it (git push -u origin development)" if local else
                     "create it (git switch -c development && git push -u origin development)") + "; every job branches from it")
    if facts.get("no_mistakes_declined"):
        notes.append("no-mistakes is not installed: project.md says `no-mistakes: declined`, so /factory ship commits without the pipeline")
    notes.append("review factory/project.md (fix any (unverified) values), then run /factory <feature>")
    out["notes"] = notes
    doc = run(sys.executable, str(SKILL / "scripts/fctl.py"), "doctor", cwd=root)
    try:
        dj = json.loads(doc.stdout)
        out["doctor"] = {"exit": doc.returncode, "problems": dj.get("problems", []), "missing_fields": dj.get("missing_fields", []),
                         "warnings": dj.get("warnings", [])}
    except ValueError:
        out["doctor"] = {"exit": doc.returncode, "problems": [(doc.stdout + doc.stderr).strip()[-400:]], "missing_fields": [], "warnings": []}
    return out


def git_root():
    r = run("git", "rev-parse", "--show-toplevel")
    if r.returncode != 0:
        return None, None
    root = Path(r.stdout.strip())
    common = Path(run("git", "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root).stdout.strip())
    main = common.parent if common.name == ".git" else None
    return root, (main if main and main.resolve() != root.resolve() else None)


# ---------- output ----------

def show(res):
    L = []
    if m := res.get("machine"):
        L.append("Machine")
        for k, v in m["agents"].items():
            L.append(f"  agent  {'' if k == '_' else k + ': '}{v}")
        for k, v in m["wrappers"].items():
            L.append(f"  bin    {k}: {v}")
        if m.get("path_hint"):
            L.append(f"  PATH   {m['path_hint']}")
        L.append("Tools")
        for t, v in m["tools"]["required"].items():
            L.append(f"  {'ok ' if v['found'] else 'MISSING'}  {t:<14} required: {v['for']}")
        for t, v in m["tools"]["optional"].items():
            L.append(f"  {'ok ' if v['found'] else '-- '}  {t:<14} {v['for']}" + ("" if v["found"] else f"  -> fallback: {v['fallback']}"))
    if p := res.get("project"):
        L.append(f"Project {p['root']}")
        for k, v in p.get("files", {}).items():
            L.append(f"  factory/{k}: {v}")
        if "gitignore" in p:
            L.append(f"  .gitignore: {p['gitignore']}")
        if dr := p.get("doctor"):
            L.append(f"  F doctor: {len(dr['problems'])} problems, {len(dr['missing_fields'])} missing fields, {len(dr['warnings'])} warnings")
            L += [f"    problem: {x}" for x in dr["problems"]] + [f"    missing: {x}" for x in dr["missing_fields"]] + [f"    warning: {x}" for x in dr["warnings"]]
        L.append("Next")
        L += [f"  - {n}" for n in p.get("notes", [])]
    if res.get("skipped_project"):
        L.append(f"Project: {res['skipped_project']}")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="F init", description="/factory init: machine setup + repo bootstrap (idempotent)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--machine-only", action="store_true")
    g.add_argument("--project-only", action="store_true")
    ap.add_argument("--project-agents", action="store_true", help="install agents into the repo's .claude/agents/")
    ap.add_argument("--force", action="store_true", help="replace customized agents, foreign wrappers and project.md (with backups)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res, rc = {"skill_dir": str(SKILL)}, 0
    root, main_root = git_root()
    if root:
        os.chdir(root)  # fctl helpers read factory/project.md relative to the repo root
    if a.project_agents and not root:
        print("init: --project-agents needs a git repo (run it in the repo)", file=sys.stderr)
        return 2
    if not a.project_only:
        agents_dir = (root / ".claude/agents") if a.project_agents else Path.home() / ".claude/agents"
        wr, hint = install_wrappers(Path.home() / ".local/bin", a.force)
        tools = probe()
        res["machine"] = {"agents": install_agents(agents_dir, a.force), "wrappers": wr, "path_hint": hint, "tools": tools}
        if missing := [t for t, v in tools["required"].items() if not v["found"]]:
            res["machine"]["missing_required"] = missing
            rc = 1
    if not a.machine_only:
        if not root:
            if a.project_only:
                print("init: not inside a git repo (run `git init` first, or use --machine-only)", file=sys.stderr)
                return 2
            res["skipped_project"] = "not inside a git repo: machine setup only"
        elif "/.claude/worktrees/" in str(root) + "/":
            res["skipped_project"] = "a .claude/worktrees/ checkout: run init in the repo itself"
        elif main_root and (main_root / "factory").is_dir():
            res["skipped_project"] = "a linked worktree of a repo that already has factory/: run `F adopt` instead"
        else:
            res["project"] = bootstrap(root, a.force)
            if res["project"]["doctor"]["problems"] or res["project"]["doctor"]["exit"]:
                rc = 1
    print(json.dumps(res, indent=2) if a.json else show(res))
    return rc


if __name__ == "__main__":
    sys.exit(main())
