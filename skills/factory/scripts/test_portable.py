#!/usr/bin/env python3
"""The published skills are portable: no personal or private-project names, paths or secrets in any file, a lean launch
settings file with nothing machine-specific, all 8 agents bundled, the portable model default, and a fresh machine with
no optional tools still gets a working factory (Slopcheck: no, no-mistakes: declined, no Code navigation, clean doctor).
Run: python3 test_portable.py"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
DIRS = [SKILL] + [d for d in (SKILL.parent / "app-build-starter",) if d.is_dir()]
# sha256 prefixes of forbidden word tokens (owner and private project names, internal model alias), so this file
# itself names none of them
BANNED = {"e560f6cb8384862b", "2beda7d892608f5f", "b30560b4f8f9bac0", "84c73365d25a8fbc", "5db6810e7cf9ff07",
          "f6b248c5826fef16", "a1026933afe80620", "082165273b987f9c", "08db7729f5fe4b97", "488964c388743197",
          "fea0c432ca8d650c", "991161258a7cb804", "ad45f8df7993b70a", "53e59e73286bf9d4", "b2bafec946916229",
          "09cf980b5ff304ac", "fd312cf66ecfd283"}
SECRETS = re.compile(r"/[U]sers/|gh[opsu]_[A-Za-z0-9]{20,}|\bs[k]-[A-Za-z0-9_-]{20,}|A[K]IA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY")
LOCAL_PATHS = re.compile(r"~/develop[m]ent/")

# 1. no leaks, no junk files
hits = []
for d in DIRS:
    for p in d.rglob("*"):
        if p.is_dir() or "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        assert not p.name.startswith(".env"), f"env file shipped: {p}"
        try:
            text = p.read_text()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            toks = {hashlib.sha256(t.encode()).hexdigest()[:16] for t in re.findall(r"[a-z0-9]+", line.lower())}
            if toks & BANNED or SECRETS.search(line) or LOCAL_PATHS.search(line):
                hits.append(f"{p.relative_to(SKILL.parent)}:{n}: {line.strip()[:100]}")
assert not hits, "leaked strings:\n" + "\n".join(hits)
assert not list(SKILL.glob("factory/jobs")) and not (SKILL / "factory").exists(), "factory/ job state shipped"

# 2. lean launch settings: exactly the portable keys, no hooks or plugins
cfg = json.loads((SKILL / "launch/settings.json").read_text())
assert cfg == {"disableClaudeAiConnectors": True, "syncClaudeAiPlugins": False, "syncClaudeAiSkills": False, "allowedMcpServers": [],
               "enableArtifact": False, "skillListingMaxDescChars": 80,
               "permissions": {"deny": ["ScheduleWakeup", "ReportFindings"]}}, cfg

# 3. all 8 agents bundled, each named for its file
ROLES = ("approver", "builder", "code", "database", "security", "shipper", "spec-writer", "uiux")
for r in ROLES:
    t = (SKILL / f"agents/factory-{r}.md").read_text()
    assert re.search(rf"^name: factory-{r}$", t, re.M), r
assert sorted(p.name for p in (SKILL / "agents").glob("factory-*.md")) == sorted(f"factory-{r}.md" for r in ROLES)

# 4. portable defaults: opus spec-writer, slopcheck from PATH only
sys.path.insert(0, str(HERE))
import fctl  # noqa: E402
assert fctl._model({"id": "x", "rounds": []}, "spec-writer") == "opus"
assert fctl.LOCAL_SLOPCHECK is None

# 5. a fresh machine with none of the optional tools
tmp = Path(tempfile.mkdtemp(prefix="factory-portable-")).resolve()
try:
    home, bin_, repo = tmp / "home", tmp / "bin", tmp / "repo"
    for d in (home, bin_, repo):
        d.mkdir()
    os.symlink(sys.executable, bin_ / "python3"); os.symlink(shutil.which("git"), bin_ / "git")
    (bin_ / "claude").write_text("#!/bin/sh\nexit 0\n"); (bin_ / "claude").chmod(0o755)
    env = {"HOME": str(home), "PATH": f"{bin_}:/usr/bin:/bin", "LANG": "C.UTF-8"}
    run = lambda *a, cwd=repo: subprocess.run(a, cwd=cwd, env=env, capture_output=True, text=True)
    for c in (["init", "-q", "-b", "development"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        run("git", *c)
    (repo / "package.json").write_text('{"scripts": {"test": "vitest run"}, "devDependencies": {"typescript": "5"}}\n')
    run("git", "add", "-A"); run("git", "commit", "-qm", "base")
    p = run(sys.executable, str(HERE / "init.py"), "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    res = json.loads(p.stdout)
    assert set(res["machine"]["agents"]) == {f"factory-{r}.md" for r in ROLES}, res["machine"]["agents"]
    assert all((home / ".claude/agents" / f"factory-{r}.md").exists() for r in ROLES)
    proj = (repo / "factory/project.md").read_text()
    assert "Slopcheck: no" in proj and "no-mistakes: declined" in proj and "Code navigation" not in proj, proj
    d = run(str(home / ".local/bin/F"), "doctor")
    assert d.returncode == 0 and json.loads(d.stdout)["problems"] == [], d.stdout + d.stderr
    p2 = run(sys.executable, str(HERE / "init.py"), "--json")
    r2 = json.loads(p2.stdout)
    assert p2.returncode == 0 and set(r2["machine"]["agents"].values()) == {"unchanged"} \
        and r2["project"]["files"]["project.md"].startswith("kept"), r2
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("test_portable ok")
