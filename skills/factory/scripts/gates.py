#!/usr/bin/env python3
import json, re, sqlite3, sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from autoresume import repos as all_repos  # noqa: E402

GATES = (("gate", "Script gate"), ("slow", "Slow suites"), ("code", "Code review"), ("security", "Security review"),
         ("uiux", "UI/UX review"), ("database", "Database review"), ("slopcheck", "Slopcheck"), ("approver", "Approver"),
         ("no-mistakes", "no-mistakes"))
PREFIX = {"code": "CODE", "security": "SEC", "uiux": "UIUX", "database": "DB"}
NO_WITHDRAW = ("gate", "slow", "slopcheck", "approver", "no-mistakes")
STEPS = ("rebase", "review", "test", "document", "lint", "push", "pr", "ci")
_FIRST = re.compile(r"^[\s*_`#>﻿]*(?:VERDICT:?\s*)?[*_`]*(PASS|CHANGES)\b", re.I)
_CHECK_FAIL = re.compile(r"^- (?:BLOCKING:|.*: FAIL, new against baseline)", re.M)
_ESCAPED = re.compile(r"^- (\d{4}-\d{2}-\d{2}) · ([^·]+?) · ([^·]+?) · (.+)$", re.M)


def _read(p):
    try:
        return p.read_text(errors="replace")
    except OSError:
        return ""


def _marked(text, prefix, word):
    return {x.upper() for x in re.findall(rf"\b({prefix}-\d+)\**\s*(?:`[^`\n]*`\s*)?(?:[—:-]+\s*)?(?:was\s+)?{word}", text, re.I)}


def _blank():
    return {"ran": 0, "jobs_ran": 0, "blocked": 0, "new": 0, "fixed": 0, "withdrawn": 0, "unique": 0, "unique_jobs": []}


def _seq(seq):
    s = _blank()
    s["ran"] = len(seq)
    for i, n in enumerate(seq):
        if n:
            s["blocked"] += 1
            s["new"] += n
            s["fixed"] += n if any(not x for x in seq[i + 1:]) else 0
    return s


def _checks(rounds, name, word):
    texts = [t for t in (_read(rd / name) for rd in rounds) if t]
    return _seq([max(1, len(_CHECK_FAIL.findall(t))) if t.startswith(f"{word}: FAIL") else 0 for t in texts])


def _review(job, rounds, role):
    s, ids, fixed, withdrawn = _blank(), set(), set(), set()
    for rd in rounds:
        text = _read(rd / f"{role}.md")
        lines = [l for l in text.splitlines() if l.strip()]
        m = _FIRST.match(lines[0]) if lines else None
        if not m or "Auto-pass:" in text or re.search(r"^Carried from round", text, re.M):
            continue
        s["ran"] += 1
        s["blocked"] += m.group(1).upper() == "CHANGES"
        ids |= {x.upper() for x in re.findall(rf"\b{PREFIX[role]}-\d+\b", text)}
        fixed |= _marked(text, PREFIX[role], "fixed")
        withdrawn |= _marked(text, PREFIX[role], "withdrawn")
    board = (job.get("false_alarms") or {}).get(role, 0) or 0
    s["new"], s["fixed"] = len(ids), len(fixed & ids)
    s["withdrawn"] = max(len(withdrawn), board) if role != "security" or "disproved" in job or (job.get("started") or "") >= "2026-11-11" else len(withdrawn)
    return s


def _slop(job):
    return _seq([int(r["slopgate"] == "WORSE") for r in job.get("rounds") or [] if r.get("slopgate") in ("OK", "WORSE")])


def _approver(jd):
    files = sorted(jd.glob("decision*.md"), key=lambda p: (p.name == "decision.md", int((re.findall(r"\d+", p.name) or [0])[0])))
    return _seq([int(_read(p).lstrip().upper().startswith("ESCALATE")) for p in files])


def _nm_runs(db, root):
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = con.execute("select r.branch, r.created_at, r.id, s.id, s.step_name, s.status, x.trigger_type, x.findings_json, x.selected_finding_ids "
                           "from runs r join repos p on p.id = r.repo_id join step_results s on s.run_id = r.id "
                           "left join step_rounds x on x.step_result_id = s.id where p.working_path = ?", (str(root),)).fetchall()
        con.close()
    except sqlite3.Error:
        return {}
    out = {}
    for branch, at, run, sid, step, status, trig, fj, sel in rows:
        st = out.setdefault(run, {"branch": branch, "at": at, "steps": {}})["steps"].setdefault(
            sid, {"step": step, "status": status, "ids": set(), "fixed": set(), "fixes": 0})
        try:
            found = (json.loads(fj) or {}).get("findings") or [] if fj else []
            st["ids"] |= {f.get("id") for f in found if isinstance(f, dict) and f.get("id")}
        except (ValueError, AttributeError):
            pass
        if trig == "auto_fix":
            try:
                picked = [x for x in json.loads(sel or "[]") if isinstance(x, str)]
            except ValueError:
                picked = []
            st["fixed"] |= set(picked)
            st["fixes"] += not picked
    return out


def _nm(runs, steps):
    s = _blank()
    for run in runs:
        ran = [r for r in run["steps"].values() if r["status"] not in ("pending", "skipped")]
        if not ran:
            continue
        s["ran"] += 1
        hit = False
        for r in ran:
            fixed = len(r["fixed"]) + r["fixes"]
            blocked = fixed > 0
            hit |= blocked
            t = steps.setdefault(r["step"], {"ran": 0, "blocked": 0, "new": 0, "fixed": 0})
            t["ran"] += 1
            t["blocked"] += blocked
            t["new"] += len(r["ids"])
            t["fixed"] += fixed
            s["new"] += len(r["ids"])
            s["fixed"] += fixed
        s["blocked"] += hit
    return s


def _owner(runs, jobs):
    starts = {}
    for j in jobs:
        if j.get("branch"):
            t = datetime.fromisoformat((j.get("started") or j.get("created") or "1970-01-01T00:00:00Z").replace("Z", "+00:00")).timestamp()
            starts.setdefault(j["branch"], []).append((t, j["id"]))
    out = {}
    for run in runs.values():
        cands = sorted(starts.get(run["branch"], []))
        if cands:
            out.setdefault(max((c for c in cands if c[0] <= (run["at"] or 0)), default=cands[0])[1], []).append(run)
    return out


def _jobs(root):
    out = []
    for name in ("board.json", "board.archive.json"):
        try:
            out += json.loads((root / "factory" / name).read_text()).get("jobs", [])
        except (OSError, ValueError):
            pass
    return out


def report(roots, since, until, db=None):
    db = db or Path.home() / ".no-mistakes/state.sqlite"
    tot = {k: _blank() for k, _ in GATES}
    steps, escaped, njobs = {}, [], 0
    for root in roots:
        jobs = _jobs(root)
        nm = _owner(_nm_runs(db, root), jobs) if Path(db).exists() else {}
        for job in jobs:
            d = (job.get("started") or job.get("created") or "")[:10]
            if not d or not since <= d < until:
                continue
            njobs += 1
            jd = root / "factory/jobs" / job["id"]
            rounds = sorted((p for p in (jd / "rounds").glob("*") if p.name.isdecimal()), key=lambda p: int(p.name))
            per = {"gate": _checks(rounds, "gate.md", "GATE"), "slow": _checks(rounds, "slow-checks.md", "SLOW"),
                   **{r: _review(job, rounds, r) for r in PREFIX}, "slopcheck": _slop(job), "approver": _approver(jd),
                   "no-mistakes": _nm(nm.get(job["id"], []), steps)}
            blockers = [k for k, v in per.items() if v["blocked"]]
            for k, v in per.items():
                for f in ("ran", "blocked", "new", "fixed", "withdrawn"):
                    tot[k][f] += v[f]
                tot[k]["jobs_ran"] += v["ran"] > 0
            if len(blockers) == 1:
                tot[blockers[0]]["unique"] += 1
                tot[blockers[0]]["unique_jobs"].append(job["id"])
        for m in _ESCAPED.finditer(_read(root / "factory/escaped.md")):
            if since <= m.group(1) < until:
                escaped.append({"date": m.group(1), "job": m.group(2).strip(), "category": m.group(3).strip(), "what": m.group(4).strip()})
    gates = [{"gate": k, "name": n, **tot[k], **({"withdrawn": None} if k in NO_WITHDRAW else {})} for k, n in GATES]
    return {"since": since, "until": until, "repos": [r.name for r in roots], "jobs": njobs, "gates": gates,
            "no_mistakes_steps": {k: steps[k] for k in sorted(steps, key=lambda x: STEPS.index(x) if x in STEPS else 99)},
            "escaped": escaped}


def compare(roots, today=None, db=None):
    today = today or date.today()
    end, mid, start = today + timedelta(days=1), today - timedelta(days=29), today - timedelta(days=59)
    return {"current": report(roots, mid.isoformat(), end.isoformat(), db), "previous": report(roots, start.isoformat(), mid.isoformat(), db)}


def _cell(v):
    return "-" if v is None else str(v)


def table(rep):
    lines = ["| Gate | Ran | Blocked | New findings | Fixed | Withdrawn | Unique catches |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {g['name']} | {g['ran']} | {g['blocked']} | {g['new']} | {g['fixed']} | {_cell(g['withdrawn'])} | {g['unique']} |" for g in rep["gates"]]
    lines.append(f"| Escaped (missed by every gate) | - | - | {len(rep['escaped'])} | - | - | - |")
    st = rep["no_mistakes_steps"]
    if st:
        lines += ["", "no-mistakes fixes by step: " + ", ".join(f"{k} {v['fixed']} (blocked {v['blocked']} of {v['ran']})" for k, v in st.items()) + "."]
    return "\n".join(lines)


def observations(rep):
    g = {x["gate"]: x for x in rep["gates"]}
    out = []
    if rep["escaped"]:
        e = rep["escaped"]
        out.append(f"{len(e)} bug{'s' if len(e) > 1 else ''} escaped every gate: " + "; ".join(f"{x['job']} ({x['category']})" for x in e[:3]) + ".")
    idle = sorted((x for x in g.values() if x["jobs_ran"] >= 5 and not x["blocked"]), key=lambda x: -x["jobs_ran"])
    if idle:
        out.append("; ".join(f"{x['name']} blocked 0 of {x['jobs_ran']} jobs" for x in idle[:2])
                   + (": candidates" if len(idle) > 1 else ": a candidate") + " to cut or retune.")
    top = max(g.values(), key=lambda x: x["unique"])
    if top["unique"]:
        out.append(f"{top['name']} had {top['unique']} unique catch{'es' if top['unique'] > 1 else ''}, blocks no other gate made: "
                   + ", ".join(top["unique_jobs"][:3]) + ("…" if top["unique"] > 3 else "") + ".")
    noisy = [x for x in g.values() if x["withdrawn"] and x["new"] >= 3 and x["withdrawn"] / x["new"] >= .25]
    if noisy:
        x = max(noisy, key=lambda x: x["withdrawn"] / x["new"])
        out.append(f"{x['name']} withdrew {x['withdrawn']} of {x['new']} findings as false alarms.")
    shadow = sorted((x for x in g.values() if x["blocked"] >= 3 and not x["unique"]), key=lambda x: -x["blocked"])
    if shadow:
        x = shadow[0]
        out.append(f"{x['name']} blocked {x['blocked']} times, but another gate also blocked every one of those jobs.")
    return out[:3]


def markdown(rep, title):
    head = [f"# Factory gates, {title}", "",
            f"{rep['jobs']} jobs started {rep['since']} to {(date.fromisoformat(rep['until']) - timedelta(days=1)).isoformat()}, "
            f"in {', '.join(rep['repos']) or 'no repos'}. A gate blocks on CHANGES, FAIL, WORSE or ESCALATE; a unique catch is a job "
            "where it was the only gate that blocked.", "", table(rep), ""]
    obs = observations(rep)
    return "\n".join(head + ([f"- {o}" for o in obs] if obs else ["- Nothing stands out this period."])) + "\n"


def _roots(arg):
    if arg == "all":
        return sorted(set(all_repos()))
    if arg:
        return [Path(arg).expanduser().resolve()]
    here = Path("factory").resolve()
    return [here.parent] if (here / "project.md").exists() else sorted(set(all_repos()))


def main(argv):
    opts, flags = {}, set()
    it = iter(argv)
    for a in it:
        if a in ("--json", "--markdown"):
            flags.add(a)
        elif a in ("--since", "--month", "--repo"):
            opts[a] = next(it, "")
        else:
            opts["bad"] = a
    since, month = opts.get("--since"), opts.get("--month")
    if ("bad" in opts or flags == {"--json", "--markdown"} or (since and month) or (since is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", since))
            or (month is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month)) or opts.get("--repo") == ""):
        print("usage: F gates [--since YYYY-MM-DD | --month YYYY-MM] [--repo all|<path>] [--json | --markdown]")
        return 2
    if month:
        y, m = map(int, month.split("-"))
        since, until, title = f"{month}-01", (date(y + m // 12, m % 12 + 1, 1)).isoformat(), month
    else:
        since = since or (date.today() - timedelta(days=29)).isoformat()
        until, title = (date.today() + timedelta(days=1)).isoformat(), f"since {since}"
    roots = _roots(opts.get("--repo"))
    missing = [str(r) for r in roots if not (r / "factory").is_dir()]
    if missing:
        print(f"no factory/ in {', '.join(missing)}")
        return 2
    rep = report(roots, since, until)
    if "--json" in flags:
        print(json.dumps(rep, indent=1))
    elif "--markdown" in flags:
        print(markdown(rep, title), end="")
    else:
        print(f"{rep['jobs']} jobs started since {since} in {', '.join(rep['repos'])}\n\n{table(rep)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
