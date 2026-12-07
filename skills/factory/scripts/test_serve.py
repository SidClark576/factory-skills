#!/usr/bin/env python3
"""`fctl.py serve` and `dash`: each repo has its own dashboard. serve: only this repo's factory/ under r/<name>/, a foreign Host or an
unmarked POST is refused, POST /shutdown with X-Factory: stop ends it. dash: the first free port from the base, kept per repo, never
another repo's saved port or a port something else holds. Run: python3 test_serve.py"""
import http.client, json, os, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
F = str(HERE / "fctl.py")
sys.path.insert(0, str(HERE))
home = Path(tempfile.mkdtemp(prefix="factory-home-")).resolve()


def mkrepo(name):
    r = home / "Documents" / name
    (r / "factory/jobs/001-a").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    (r / "factory/board.json").write_text('{"jobs": [{"id": "001-a"}]}'); (r / "factory/project.md").write_text("x\n")
    (r / ".env").write_text("SECRET=1\n")
    return r


def freeport():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


root = mkrepo("app-one"); other = mkrepo("app-two")
port = freeport(); base = f"http://127.0.0.1:{port}"
proc = subprocess.Popen([sys.executable, F, "serve", str(port)], cwd=root / "factory", env={**os.environ, "HOME": str(home)})  # a subfolder: main() cds to the repo root


def status(path, method="GET", headers=None):
    try:
        return urllib.request.urlopen(urllib.request.Request(base + path, method=method, headers=headers or {}), timeout=2).status
    except urllib.error.HTTPError as e:
        return e.code


def raw(path):  # status without following redirects
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    c.request("GET", path)
    return c.getresponse().status


def get(path):
    return urllib.request.urlopen(base + path, timeout=2).read().decode()


try:
    for _ in range(50):
        try:
            if status("/repos.json") == 200: break
        except OSError:
            time.sleep(0.1)
    assert status("/repos.json") == 200 and status("/repos.json", "HEAD") == 200
    assert status("/board.json") == 404 and status("/jobs/001-a/walkthrough.html") == 404 and status("/project.md") == 404   # only r/ is files
    assert [r["name"] for r in json.loads(get("/repos.json"))["repos"]] == ["app-one"], "one dashboard, one repo"
    assert json.loads(get("/r/app-one/board.json"))["jobs"][0]["id"] == "001-a"
    assert status("/r/app-two/board.json") == 404 and status("/r/nope/board.json") == 404, "another repo is not served here"
    assert raw("/r/app-one/jobs/001-a") == 404 and status("/r/app-one/jobs/001-a/") == 200   # a folder needs its slash
    (root / "factory/jobs/001-a/walkthrough.html").write_text("<p>map</p>")
    csp = lambda path: urllib.request.urlopen(base + path, timeout=2).headers.get("Content-Security-Policy")
    assert csp("/r/app-one/jobs/001-a/walkthrough.html") == "sandbox allow-scripts allow-popups", "job HTML runs sandboxed"
    assert csp("/r/app-one/jobs/001-a/Walkthrough%2EHTML") is not None, "no suffix trick escapes it"
    assert csp("/") is None and csp("/repos.json") is None, "the dashboard itself is not sandboxed"
    assert status("/r/app-one/../.env") == 404 and status("/r/app-one/%2e%2e/.env") == 404, "only factory/ is served"
    page = get("/")
    assert "<title>Factory</title>" in page and page == HERE.parent.joinpath("dashboard.html").read_text()
    assert get("/index.html") == page
    assert status("/repos.json", headers={"Host": f"evil.example:{port}"}) == 403
    assert status("/board.json", headers={"Host": f"evil.example:{port}"}) == 403, "foreign Host (DNS rebinding) must be refused"
    assert status("/board.json", "HEAD", {"Host": f"evil.example:{port}"}) == 403
    assert status("/shutdown", "POST") == 404, "a POST without the header must not stop it"
    assert proc.poll() is None
    assert status("/shutdown", "POST", {"X-Factory": "stop", "Host": f"evil.example:{port}"}) == 403
    assert status("/shutdown", "POST", {"X-Factory": "stop"}) == 204
    assert proc.wait(timeout=5) == 0
finally:
    proc.kill()

# dash: the port is the first free one from the base, kept per repo, and never another repo's
import fctl  # noqa: E402
os.environ["HOME"] = str(home); fctl.HOME = home  # autoresume.repos() reads ~/Documents
import autoresume  # noqa: E402
autoresume.HOME = home
with socket.socket() as s:
    s.bind(("127.0.0.1", 0)); b0 = s.getsockname()[1]
fctl.DASHBOARD_PORT = b0
blocker = socket.socket(); blocker.bind(("127.0.0.1", b0)); blocker.listen()               # something else holds the base port
os.chdir(root); fctl._main_root.cache_clear() if hasattr(fctl._main_root, "cache_clear") else None
p1, running = fctl.dash(); assert p1 == b0 + 1 and not running, p1                         # base taken: next one, nothing stopped
assert (root / "factory/.dashboard-port").read_text().strip() == str(p1)
assert fctl.dash() == (p1, False)                                                          # same repo, same port while free
os.chdir(other); p2, _ = fctl.dash(); assert p2 not in (b0, p1), p2                         # a second repo gets its own port
blocker.close()
os.chdir(root); assert fctl.dash()[0] == p1                                                # the first repo keeps its place
(other / "factory/.dashboard-port").write_text(f"{b0}\n"); (root / "factory/.dashboard-port").unlink()
assert fctl.dash()[0] == b0 + 1, "another repo's saved port is never taken, even while it is stopped"
(root / "factory/.dashboard-port").write_text("8002\n")
assert fctl.dash()[0] >= b0, "a retired 80xx port file is ignored"
# a dashboard that already answers as this repo is reused, never started twice
os.chdir(root); p3 = freeport(); (root / "factory/.dashboard-port").write_text(f"{p3}\n")
srv = subprocess.Popen([sys.executable, F, "serve", str(p3)], cwd=root, env={**os.environ, "HOME": str(home)}, stdout=subprocess.DEVNULL)
try:
    for _ in range(50):
        if fctl._dash_answers(p3, "app-one"): break
        time.sleep(0.1)
    assert fctl.dash() == (p3, True)
    again = subprocess.run([sys.executable, F, "serve"], cwd=root, env={**os.environ, "HOME": str(home)}, capture_output=True, text=True, timeout=30)
    assert "already running" in again.stdout and again.returncode == 0, again.stdout
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{p3}/shutdown", method="POST", headers={"X-Factory": "stop"}), timeout=2)
    assert srv.wait(timeout=5) == 0
finally:
    srv.kill()
print("ok")
