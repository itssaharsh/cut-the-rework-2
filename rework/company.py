"""Load one company, only what the arm allows, and turn every record into typed evidence."""

import datetime as dt
import json
import os
import re
import warnings
from collections import defaultdict
from functools import lru_cache

# (human context, approver context); the company card is never read, so card_off is the same as full
ARMS = {"off": (False, False), "on": (True, False), "full": (True, True), "card_off": (True, True)}


# rd, wr and pdate follow the kit's baselines/plain_code.py (MIT, see NOTICE)
def rd(p):
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return json.load(f) if p.endswith(".json") else json.loads(f"[{','.join(x for x in f if x.strip())}]")


def wr(p, rows):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        if isinstance(rows, dict):
            json.dump(rows, f)
        else:
            f.writelines(json.dumps(r) + "\n" for r in rows)


def pdate(s, where):
    """A written date, or None. One that is there but cannot be read is reported with its file, never passed over."""
    day = read_date(str(s)) if s else None
    if s and not day:
        warnings.warn(f"{where}: cannot read the date {s!r}", stacklevel=2)
    return day


@lru_cache(maxsize=None)
def read_date(s):
    """Year first, day first or the month as a word, with any marks between them. A time behind the date is left out."""
    s = re.sub(r"(?<=\d)(?:T\d\d|,? +\d{1,2}:\d\d).*", "", s.strip())
    s = re.sub(r"[-/., ]+", " ", re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", s))
    for f in ("%Y %m %d", "%d %m %Y", "%Y%m%d", "%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def alternation(words):
    return (
        re.compile("|".join(map(re.escape, sorted(set(words), key=len, reverse=True)))) if words else re.compile("(?!)")
    )


def layout(rows, entities, pids, titles):
    """Name the eleven columns of a system log from their values, never from their field names."""
    keys = list(rows[0])
    col = {k: [r.get(k) for r in rows] for k in keys}
    out = {}
    share = lambda k, ok: sum(map(ok, col[k])) / len(rows)
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    out["entity"] = max(keys, key=lambda k: share(k, entities.__contains__))
    out["process"] = max(keys, key=lambda k: share(k, pids.__contains__))
    rest = [k for k in keys if k not in out.values()]
    people = [k for k in rest if any(isinstance(v, str) and v.lower() in titles for v in col[k])]
    people.sort(key=lambda k: -share(k, lambda v: v is not None))
    if people:
        out["performer"] = people[0]
    if len(people) > 1:
        out["approver"] = people[1]
    rest = [k for k in rest if k not in people]
    numeric = [k for k in rest if share(k, num) > 0.5 and len(set(col[k])) > 2]
    words = [k for k in rest if k not in numeric]
    text = max(words, key=lambda k: len({str(v) for v in col[k]}))
    out["activity"] = text
    flag = [k for k in words if k != text and len({str(v) for v in col[k]}) <= 3]
    if flag:
        out["manual"] = flag[0]
    tot = {k: sum(v or 0 for v in col[k]) for k in numeric}
    never_over = lambda a, b: all((x or 0) <= (y or 0) for x, y in zip(col[a], col[b]))
    runs = max(numeric, key=lambda k: (sum(never_over(o, k) for o in numeric), tot[k]))
    out["runs"] = runs
    if "approver" in out:  # work only waits where somebody signs off
        idle = [
            k for k in numeric if k != runs and all(not v for v, a in zip(col[k], col[out["approver"]]) if a is None)
        ]
        if idle:
            out["wait"] = min(idle, key=lambda k: tot[k]) if len(idle) > 1 else idle[0]
    left = [k for k in numeric if k not in out.values()]
    # work is amended more often than sent back: up to 40% of a step's runs against 30% in every training log
    peak = lambda k: max((r[k] or 0) / r[runs] for r in rows if r[runs])
    parts = sorted((k for k in left if never_over(k, runs)), key=peak)[:2]
    for name, k in zip(("back", "amend"), parts):
        out[name] = k
    mins = [k for k in left if k not in parts]
    if mins:
        out["mins"] = mins[0]
    return out


class Company:
    def __init__(self, path, arm="full", curve=None):
        human, approver = ARMS[arm]
        r = lambda f: rd(f"{path}/{f}")
        self.c = r("company.json")
        self.jobs = self.c["score_jobs"]
        self.procs = {p["pid"]: p for p in r("processes.jsonl")}
        self.checks = r("checklists.jsonl")
        self.notes = r("notes.jsonl")
        self.rules = r("rules.jsonl")
        dated = lambda p, f: {
            **p,
            "certificates": {k: pdate(v, f"{path}/{f}") for k, v in p["certificates"].items()},
        }
        self.people = {p["id"]: dated(p, "people.jsonl") for p in r("people.jsonl")}
        self.agents = {a["aid"]: a for a in r("agents.jsonl")}
        self.agent_logs = r("agent_logs.jsonl")
        self.items = r("context_items.jsonl")
        self.requests = {
            q["rid"]: {**q, "start": pdate(q["start"], f"{path}/requests.jsonl")} for q in r("requests.jsonl")
        }
        self.drafts = r("planted/drafts.jsonl")
        self.events = {
            m: [
                dated(e, f"events/m{m}.jsonl") if e["type"] == "person" else e
                for e in r(f"events/m{m}.jsonl")
                if human or e["type"] != "person_context"
            ]
            for m in range(1, 7)
        }
        self.given = {j: r(f"given/job{j}.jsonl") for j in (1, 2, 3, 4, 5, 6)}
        self.given[7] = r("given/job7.json")
        self.given["2m"] = r("given/job2_meta.json")
        self.style = {x["id"]: x for x in r("context/human/people_context.jsonl")} if human else {}
        self.fit = r("context/human/style_fit.json") if human else {}
        self.present = r("context/human/presentation_items.jsonl") if human else []
        self.approved = {
            j: r(f"context/approver/approved_job{j}.jsonl") if approver and curve is None else [] for j in range(1, 7)
        }
        corrections = r("context/approver/corrections.jsonl") if approver else []
        self.corrections = sorted(corrections, key=lambda c: c["seq"])[:curve]  # the file is not always in this order
        self.sponsor = r("context/approver/sponsor_history.jsonl") if approver else []
        self.roles = {x["id"]: x for x in self.c["roles"]}
        self.depts = {d["id"]: d for d in self.c["depts"]}
        self.titles = {}
        for x in self.c[
            "roles"
        ]:  # a group role can share a title with a department role; the department role does the work
            if x["title"].lower() not in self.titles or x["dept"]:
                self.titles[x["title"].lower()] = x["id"]
        names = [p["name"] for p in self.people.values()] + [
            e["name"] for ev in self.events.values() for e in ev if e["type"] == "person"
        ]
        self.rx = {
            "proc": alternation([p["name"] for p in self.procs.values()]),
            "person": alternation(names),
            "role": alternation([x["title"] for x in self.c["roles"]]),
            "sys": alternation([s["name"] for s in self.c["systems"]]),
        }
        self.pid_of = {p["name"]: p["pid"] for p in self.procs.values()}
        self.person_of = defaultdict(list)
        for p in self.people.values():
            self.person_of[p["name"]].append(p["id"])
        self.logs = [x for s in self.c["systems"] for x in self.read_log(s["id"], r(f"logs/{s['id']}.jsonl"))]

    def read_log(self, system, rows):
        """The rows of one system's log under our own field names."""
        if not rows:
            return
        columns = layout(rows, set(self.c["entities"]), set(self.procs), self.titles)
        for row in rows:
            x = {k: row.get(column) for k, column in columns.items()}
            who = lambda k: self.titles.get(str(x.get(k)).lower())
            yield {
                "sys": system,
                "entity": x["entity"],
                "pid": x["process"],
                "label": str(x["activity"]),
                "perf": who("performer"),
                "appr": who("approver"),
                "manual": str(x.get("manual")).lower() in ("true", "y", "yes", "1"),
                **{k: x.get(k) or 0 for k in ("runs", "back", "amend", "wait", "mins")},
            }
