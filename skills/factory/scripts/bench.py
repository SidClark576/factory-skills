#!/usr/bin/env python3
"""Factory benchmark: how the whole factory and each agent performs, from every repo's board.json and job files.
Read-only on the repos. Prints JSON; --save also writes ~/.claude/factory-bench/<date>.json so later runs can compare.
Run: python3 bench.py [--since YYYY-MM-DD] [--save]"""
import json, re, statistics as st, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from autoresume import repos  # noqa: E402  the same repo list

OUT = Path.home() / ".claude/factory-bench"
REVIEWERS = ("code", "security", "uiux", "database")
PREFIX = {"code": "CODE", "security": "SEC", "uiux": "UIUX", "database": "DB"}
VERDICT = re.compile(r"^VERDICT:\s*(PASS|CHANGES)", re.M)


def med(xs):
    return round(st.median(xs), 1) if xs else None


def pct(a, b):
    return round(100 * a / b) if b else None


def units(j, agent):
    return ((j.get("usage") or {}).get("by_agent") or {}).get(agent, {}).get("units") or 0


def first_line(p):
    try:
        return p.read_text(errors="replace").lstrip().split("\n", 1)[0]
    except OSError:
        return ""


def jobs(since):
    for r in repos():
        b = r / "factory/board.json"
        if not b.exists():
            continue
        esc = (r / "factory/escaped.md").read_text(errors="replace") if (r / "factory/escaped.md").exists() else ""
        a = r / "factory/board.archive.json"  # entries `F archive` moved out of the board: the numbers still count them
        for j in json.loads(b.read_text()).get("jobs", []) + (json.loads(a.read_text())["jobs"] if a.exists() else []):
            if (j.get("started") or j.get("created") or "")[:10] >= since:
                yield r, j, esc


def bench(since="0000"):
    js = list(jobs(since))
    shipped = [(r, j) for r, j, _ in js if j.get("stage") == "shipped"]
    tot = lambda j: (j.get("usage") or {}).get("units") or (j.get("tokens") if isinstance(j.get("tokens"), (int, float)) else 0) or 0
    factory = {
        "jobs": len(js), "shipped": len(shipped),
        "cancelled": sum(j.get("stage") in ("cancelled", "failed") for _, j, _ in js),
        "first_round_pass_pct": None, "median_rounds": med([len(j.get("rounds") or []) for _, j in shipped]),
        "fix_rounds_per_job": None, "human_rounds_per_job": round(st.mean([j.get("human_rounds") or 0 for _, j in shipped]), 2) if shipped else None,
        "median_units_m": med([tot(j) / 1e6 for _, j in shipped if units(j, "builder")]),
        "median_minutes": med([j["minutes"] for _, j in shipped if j.get("minutes")]),
        "stage_minutes": {s: med([(j.get("stage_minutes") or {}).get(s) for _, j in shipped if (j.get("stage_minutes") or {}).get(s)])
                          for s in ("intake", "spec", "build", "review", "approve", "report", "ship")},
        "escaped_bugs": sum(len(re.findall(r"^## ", e, re.M)) for e in {id(e): e for _, _, e in js}.values()),
    }
    reviewed = [j for _, j in shipped if any(v in ("PASS", "CHANGES") for x in j.get("rounds") or [] for v in (x.get("reviews") or {}).values())]
    first = [next(x for x in j["rounds"] if any(v in ("PASS", "CHANGES") for v in (x.get("reviews") or {}).values())) for j in reviewed]
    factory["first_round_pass_pct"] = pct(sum("CHANGES" not in (x.get("reviews") or {}).values() for x in first), len(first))
    factory["fix_rounds_per_job"] = round(st.mean([sum(x.get("kind") == "factory" for x in j.get("rounds") or []) - 1 for _, j in shipped]), 2) if shipped else None

    agents = {}
    # spec-writer: how often a spec had to be rewritten, and what it costs
    sw = [j for _, j, _ in js if units(j, "spec-writer")]
    agents["spec-writer"] = {"role": "spec", "runs": len(sw), "median_units_m": med([units(j, "spec-writer") / 1e6 for j in sw]),
                             "rewrite_pct": pct(sum((j.get("spec_version") or 1) > 1 for j in sw), len(sw)),
                             "median_minutes": med([(j.get("stage_minutes") or {}).get("spec") for j in sw if (j.get("stage_minutes") or {}).get("spec")])}
    # builder: rounds it needed, checks passing, erosion added
    bl = [j for _, j, _ in js if j.get("rounds")]
    rounds = [x for j in bl for x in j["rounds"] if x.get("kind") in ("factory", "quick", "final", None)]
    agents["builder"] = {"role": "build", "runs": len(rounds), "median_units_m": med([units(j, "builder") / 1e6 for j in bl if units(j, "builder")]),
                         "checks_green_pct": pct(sum("fail" not in (x.get("checks") or "") for x in rounds if x.get("checks")), sum(1 for x in rounds if x.get("checks"))),
                         "erosion_added_pct": pct(sum(bool(re.search(r"erosion [1-9]", x.get("slopcheck") or "")) for x in rounds if x.get("slopcheck")),
                                                  sum(1 for x in rounds if x.get("slopcheck"))),
                         "fix_rounds_per_job": factory["fix_rounds_per_job"],
                         "median_minutes": med([(j.get("stage_minutes") or {}).get("build") for j in bl if (j.get("stage_minutes") or {}).get("build")])}
    # reviewers: how often they stop a round, how often their findings were wrong, and misses a person caught after a PASS
    for rv in REVIEWERS:
        verdicts = [(j, i, (x.get("reviews") or {}).get(rv)) for _, j, _ in js for i, x in enumerate(j.get("rounds") or [])]
        ran = [(j, i, v) for j, i, v in verdicts if v in ("PASS", "CHANGES")]
        missed = 0
        for j in {id(j): j for j, _, _ in ran}.values():
            rs = j.get("rounds") or []
            last = max((i for jj, i, v in ran if jj is j), default=-1)
            if last >= 0 and (rs[last].get("reviews") or {}).get(rv) == "PASS" and any(x.get("kind") == "human" for x in rs[last + 1:]):
                missed += 1
        # a false alarm is a finding the reviewer later withdrew; read from its own files, since until 2026-11-11 the board's
        # security count also held the suspicions its disprove step dropped before reporting (now `disproved`)
        fa, wd = 0, {}
        for r, j, _ in js:
            ids = set()
            for f in (r / "factory/jobs" / j["id"] / "rounds").glob(f"*/{rv}.md"):
                ids.update(x.upper() for x in re.findall(rf"\b({PREFIX[rv]}-\d+)\**\s*(?:`[^`\n]*`\s*)?(?:[—:-]+\s*)?(?:was\s+)?withdrawn",
                                                          f.read_text(errors="replace"), re.I))
            fa += len(ids)
            wd[(r.name, j["id"])] = len(ids)
        # jobs reviewed after the split carry `disproved`; older security counts mixed both, so their surplus over withdrawn is the disproved part
        disproved = sum((j.get("disproved") or {}).get(rv, 0) if "disproved" in j else
                        (max((j.get("false_alarms") or {}).get(rv, 0) - wd[(r.name, j["id"])], 0) if rv == "security" else 0) for r, j, _ in js)
        agents[rv] = {"role": "review", "runs": len(ran), "changes_pct": pct(sum(v == "CHANGES" for *_, v in ran), len(ran)),
                      "false_alarms": fa, "false_alarms_per_review": round(fa / len(ran), 2) if ran else None,
                      "self_disproved": disproved, "passed_then_hand_round": missed,
                      "median_units_m": med([units(j, rv) / 1e6 for _, j, _ in js if units(j, rv)])}
    # approver: approve vs escalate
    # `started` is set once; `updated` moves on every board write (a recount, a resume)
    when = lambda j: datetime.fromisoformat((j.get("started") or "1970-01-01T00:00:00Z").replace("Z", "+00:00")).timestamp()
    decs = [(when(j), first_line(p)) for r, j, _ in js for p in (r / "factory/jobs" / j["id"]).glob("decision*.md")]
    dec = [d for _, d in decs]
    ap = sum(d.startswith("APPROVE") for d in dec)
    recent = [d for t, d in decs if t >= datetime.now().timestamp() - 7 * 86400]  # escalation rules changed since; score the current ones
    agents["approver"] = {"role": "gate", "runs": len(dec), "approve_pct": pct(ap, len(dec)), "escalate": len(dec) - ap,
                          "recent_runs": len(recent), "approve_pct_7d": pct(sum(d.startswith("APPROVE") for d in recent), len(recent)),
                          "median_units_m": med([units(j, "approver") / 1e6 for _, j, _ in js if units(j, "approver")]),
                          "median_minutes": med([(j.get("stage_minutes") or {}).get("approve") for _, j, _ in js if (j.get("stage_minutes") or {}).get("approve")])}
    so = [j.get("second_opinion") or {} for _, j, _ in js if j.get("second_opinion")]
    agents["second-opinion"] = {"role": "review", "runs": len(so), "ok_pct": pct(sum((s.get("status") or "").startswith("ok") for s in so), len(so)),
                                "serious": sum(s.get("serious") or 0 for s in so if isinstance(s.get("serious"), int))}
    # only jobs whose usage counted the builder: before 2026-11-11 `F usage` missed bb workflow agents, so those jobs read as all orchestrator
    full = [j for _, j, _ in js if units(j, "builder")]
    agents["orchestrator"] = {"role": "drive", "runs": len(js), "measured_jobs": len(full),
                              "median_units_m": med([units(j, "orchestrator") / 1e6 for j in full if units(j, "orchestrator")]),
                              "share_of_units_pct": pct(sum(units(j, "orchestrator") for j in full), sum(tot(j) for j in full))}
    factory["measured_jobs"] = len(full)

    per_repo = defaultdict(list)
    for r, j in shipped:
        per_repo[r.name].append(j)
    repos_out = {n: {"shipped": len(v), "median_rounds": med([len(j.get("rounds") or []) for j in v]),
                     "max_rounds": max(len(j.get("rounds") or []) for j in v),
                     "median_units_m": med([tot(j) / 1e6 for j in v if units(j, "builder")]),
                     "human_rounds": sum(j.get("human_rounds") or 0 for j in v)} for n, v in per_repo.items()}
    weeks = defaultdict(list)
    for _, j in shipped:
        d = (j.get("started") or j.get("created") or "")[:10]
        if d:
            weeks[datetime.strptime(d, "%Y-%m-%d").strftime("%G-W%V")].append(j)
    weeks_out = [{"week": w, "shipped": len(v), "median_rounds": med([len(j.get("rounds") or []) for j in v]),
                  "median_units_m": med([tot(j) / 1e6 for j in v if units(j, "builder")]),
                  "median_minutes": med([j["minutes"] for j in v if j.get("minutes")])} for w, v in sorted(weeks.items())]
    return {"generated": datetime.now().isoformat(timespec="minutes"), "since": since, "factory": factory,
            "agents": agents, "repos": repos_out, "weeks": weeks_out}


if __name__ == "__main__":
    a = sys.argv[1:]
    since = a[a.index("--since") + 1] if "--since" in a else "0000"
    out = bench(since)
    print(json.dumps(out, indent=1))
    if "--save" in a:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{datetime.now():%Y-%m-%d}.json").write_text(json.dumps(out, indent=1))
