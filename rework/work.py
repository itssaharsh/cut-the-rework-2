"""Jobs 2 to 5. One shared decision procedure; each company's unwritten preferences are learned from its own approved work."""

import math
import statistics
from collections import Counter, defaultdict

import numpy as np

LEVELS = [40, 120, 300, 800, 2000]
FLAGS = ("lean", "strict", "rights", "conservative", "deadline", "evidence_strict", "data_strict")
CLOSED = {"client_identity", "financial"}
INTERNAL = {"report", "handover"}


def rates(groups, k):
    """For each group of log rows, the whole-percent rate that best explains every entity's count (logs round down); the middle one when several fit."""
    rows = [x for g in groups for x in g]
    column = lambda k: np.array([x[k] for x in rows]).reshape(-1, 1)
    miss = np.abs(column(k) - column("runs") * np.arange(61) // 100)
    out, i = [], 0
    for g in groups:
        total = miss[i : i + len(g)].sum(0)
        fits = np.flatnonzero(total == total.min())
        out.append(int(fits[len(fits) // 2]) / 100 if g else None)
        i += len(g)
    return out


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))  # sum() rounds differently before Python 3.12


class Work:
    def __init__(self, ev, model):
        self.ev, self.co, self.m, self.v = ev, ev.co, model, model["vocab"]
        co = self.co
        self.E = len(co.c["entities"])
        self.step_of = {}
        self.leaving = {p: f["month"] for _, f in ev.facts if f["kind"] == "leaving" for p in co.person_of[f["person"]]}
        seen = defaultdict(list)
        by_src = {r["src"]: r for r in co.checks}
        steps = list(ev.steps.values())
        largest = [self.describe(s, by_src) for s in steps]
        for s, back, amend in zip(steps, rates(largest, "back"), rates(largest, "amend")):
            s.err, s.amend = back, amend
        self.usual_error = statistics.median([s.err for s in steps if s.logs] or [0.15])
        self.long_wait = 24  # hours
        known = [s for s in ev.steps.values() if s.level]
        average = lambda values: math.fsum(values) / max(1, len(known))
        volume, minutes = average([s.level for s in known]), average([s.mins for s in known])
        for s in ev.steps.values():  # a step without any log gets the company's average volume and time
            s.volume, s.mins = s.level or volume, s.mins or minutes
        last = defaultdict(float)
        for s in steps:
            last[s.pid] = max(last[s.pid], s.order or 0)
        for s in sorted(steps, key=lambda s: last[s.pid] - 1e-6 if s.order is None else s.order):  # a step nobody wrote down comes just before the last written one
            s.repeat = s.family == "verification" and bool(seen[(s.pid, s.obj)])
            if s.family == "verification":
                seen[(s.pid, s.obj)].append(s)
            for x in s.src:
                self.step_of[x] = s
        self.head = {d: self.boss(d) for d in co.depts}
        self.agents_seen()
        self.sort_items()

    def agents_seen(self):
        """What each agent really did in its logs, and in which systems it can work. More than 15% errors: not trusted."""
        co = self.co
        tot = defaultdict(lambda: [0, 0])
        for r in co.agent_logs:
            t = tot[(r["aid"], r["family"])]
            t[0] += r["errors"]
            t[1] += r["runs"]
        self.tally = dict(tot)
        self.trust = {k: e / max(1, n) <= 0.15 for k, (e, n) in tot.items()}
        self.systems = {a: set(g["systems"]) for a, g in co.agents.items()}

    def sort_items(self):
        """What each context item is for: how to read a kind of data, what a reviewer sends back, how a role likes to see work. Items that name a person are private."""
        co, ev = self.co, self.ev
        self.howto, self.returns, self.shows, self.private = {}, defaultdict(list), defaultdict(list), set()
        doms = {d.replace("_", " "): d for d in co.c["data_domains"]}
        for i in co.items + co.present:
            t = i["text"]
            low = t.lower()
            role = co.rx["role"].search(t)
            fam = ev.rd.famrx.search(co.rx["role"].sub(" ", t).lower())
            if co.rx["person"].search(t):
                self.private.add(i["cid"])
            elif role and i["domain"] == "human":
                self.shows[co.titles[role[0].lower()]].append(i["cid"])
            elif role and fam:
                self.returns[(co.titles[role[0].lower()], ev.rd.fam[fam[0]])].append(i["cid"])
            elif i["domain"] in doms.values() and any(
                f" {d} " in f" {low} " for d, k in doms.items() if k == i["domain"]
            ):
                self.howto[i["domain"]] = i["cid"]

    def boss(self, dept):
        """The head of a department, or the deputy when the only head is leaving."""
        top = f"{dept}-R5"
        heads = [p["id"] for p in self.co.people.values() if p["role"] == top]
        return f"{dept}-R4" if heads and all(h in self.leaving for h in heads) else top

    def describe(self, s, by_src):
        """Everything Jobs 2 to 5 need to know about one step. Returns its largest log row in each entity."""
        co, ev = self.co, self.ev
        s.pid, (s.act, s.obj) = s.key[0], s.key[1]
        lex = ev.rd.lex
        s.family = lex.family.get(s.act, "intake")
        s.domain = lex.domain.get(s.obj, "operational")
        s.amount, s.sensitive = s.obj in lex.amount, s.obj in lex.sensitive
        rows = [ev.rows[x] for x in s.src]
        own = Counter(r["owner"] for r in rows)
        s.owner = min(own, key=lambda o: (-own[o], o))
        s.dept = co.roles[s.owner]["dept"]
        s.differ = len(rows) - own[s.owner]  # entities where somebody else does it
        s.sysid = Counter(r["system"] for r in rows).most_common(1)[0][0]
        appr = Counter(x["appr"] for x in s.logs if x["appr"])
        s.approver = appr.most_common(1)[0][0] if appr else None
        s.rekey = any("rekey" in r["tags"] for r in rows)
        s.manual = all(x["manual"] for x in s.logs) if s.logs else True
        s.wait = max([x["wait"] for x in s.logs] or [0])
        s.mins = max([x["mins"] for x in s.logs] or [0])
        top = {}
        for x in s.logs:
            if x["entity"] not in top or x["runs"] > top[x["entity"]]["runs"]:
                top[x["entity"]] = x
        s.ents = {x["entity"] for x in s.logs}
        v = math.fsum(x["runs"] for x in s.logs if s.manual or not x["manual"]) / len(s.ents) * self.E if s.ents else 0
        s.level = min(LEVELS, key=lambda l: abs(math.log(max(v, 1) / l))) if v else None
        s.reading = s.instr.most_common(1)[0][0] if s.instr else "note"
        o = [by_src[x]["order"] for x in s.src if x in by_src]
        s.order = sum(o) / len(o) if o else None
        s.secure = co.depts[s.dept]["secure"]
        s.miss = max(0, self.E - len({by_src[x]["entity"] for x in s.src if x in by_src})) if o else 0
        return list(top.values())

    # Jobs 3 to 5 for one step
    def decide(self, s, P):
        drop = (
            s.rekey or s.repeat or (P["lean"] and s.act in ("notify", "send") and s.obj in INTERNAL)
        ) and not s.control
        mode = (
            "humanize"
            if s.reserved or (P["strict"] and s.amount and s.approver)
            else "automate"
            if s.reading == "clear" and not s.manual
            else "augment"
        )
        return {"keep": not drop, "mode": mode}

    def contract(self, s, P, mode):
        guarded = s.reserved or s.control
        pol = self.ev.policy.get((s.dept, s.family))
        if mode == "automate":
            rev = s.owner if s.approver or s.control or s.amount else None
        else:
            rev = pol if pol and (P["rights"] == "P" or guarded) else s.approver
        if mode != "automate" and rev == s.owner:
            rev = self.above(rev)
        t = [
            k
            for k, on in (
                ("amount_over_limit", s.amount),
                ("missing_evidence", guarded),
                ("clearance_required", s.secure),
                ("sensitive_case", s.sensitive),
                ("deadline_risk", s.wait >= self.long_wait or (P["deadline"] and (s.level or 0) >= 800)),
            )
            if on
        ]
        return {
            "performer": "AGENT" if mode == "automate" else s.owner,
            "reviewer": rev or "NONE",
            "escalation": self.head[s.dept],
            "autonomy": 0
            if mode == "humanize"
            else 1
            if mode == "augment"
            else 2
            if P["conservative"] or s.amount or s.approver or s.control
            else 3,
            "triggers": sorted(t),
            "limit": self.ev.sla.get(s.obj, 24) if s.approver else 0,
            "skill": s.family,
            "level": min(5, 2 + (guarded if s.err is None else s.err > self.usual_error) + (s.reading == "judge") + s.reserved),
            "evidence": "certified"
            if guarded or (s.reading == "judge" and P["evidence_strict"])
            else "observed"
            if s.reading == "judge"
            else "any",
        }

    def above(self, role):
        d, r = role.split("-R")
        return f"{d}-R{min(5, int(r) + 1)}"

    def agent(self, s, P, sysid=None):
        sysid = sysid or s.sysid
        closed = P["data_strict"] and (s.secure or s.domain in CLOSED)
        ok = [
            g
            for a, g in self.co.agents.items()
            if s.family in g["claims"]
            and self.trust.get((a, s.family), True)
            and (sysid == "PAPER" or sysid in self.systems[a])
            and not (closed and g["studio"])
        ]
        return min(ok, key=lambda g: (g["cost"], g["aid"]))["aid"] if ok else "NEW"

    def slot(self, s, P, c, sysid=None):
        roles = {c["escalation"], c["reviewer"]} - {"NONE"}
        cap = [self.howto[s.domain]] if s.domain in self.howto else []
        cap += [i for r in roles for i in self.shows.get(r, [])] + self.returns.get((c["reviewer"], s.family), [])
        return {"agent": self.agent(s, P, sysid), "reads": [s.domain], "capsule": sorted(set(cap) - self.private)}

    # preferences
    def decisions(self):
        """Every approved or corrected field on past work: {job: {key: {field: value}}}."""
        co = self.co
        D = defaultdict(lambda: defaultdict(dict))
        for j in (3, 4, 5):
            for r in co.approved[j]:
                D[j][r["src"]].update({k: v for k, v in r.items() if k != "src"})
        for c in co.corrections:
            if c["job"] in (3, 4, 5) and isinstance(c["key"], str):
                v = c.get("value") if c["verdict"] == "approve" else c.get("corrected")
                if v is not None:
                    D[c["job"]][c["key"]].setdefault(c["field"], v)
        for j in (3, 4, 5):  # on a job-alone company the approved earlier jobs are evidence too
            for r in co.given[j]:
                D[j][r["src"]].update({k: v for k, v in r.items() if k != "src"})
        return D

    def learn(self):
        """Keep the setting of each preference that reproduces most past decisions; fall back on how common it is in training."""
        D = self.decisions()
        P = {k: self.m["prior"][k][0][0] for k in FLAGS}
        self.support = {}
        keys = {k for j in (3, 4, 5) for k in D[j] if k in self.step_of}
        past = defaultdict(list)  # the approved rows of each step: one per entity
        for k in keys:
            past[self.step_of[k].key].append((D[3].get(k, {}), D[4].get(k, {}), D[5].get(k, {}).get("agent")))
        tried = {}

        def fit(P):
            setting = tuple(P.values())
            if setting not in tried:
                tried[setting] = reproduced(P)
            return tried[setting]

        def reproduced(P):
            n = 0
            for k, rows in past.items():
                s = self.ev.steps[k]
                d, agent, contracts = self.decide(s, P), self.agent(s, P), {}
                for a, b, e in rows:
                    n += sum(d[f] == a[f] for f in ("keep", "mode") if f in a)
                    if b:
                        mode = a.get("mode") or d["mode"]
                        c = contracts[mode] = contracts.get(mode) or self.contract(s, P, mode)
                        n += sum((c[f] == sorted(b[f])) if f == "triggers" else c[f] == b[f] for f in b if f in c)
                    n += e is not None and agent == e
            return n

        if keys:
            for _ in range(2):
                for f in FLAGS:
                    got = {v: fit({**P, f: v}) for v, _ in self.m["prior"][f]}
                    best = max(got.values())
                    self.support[f] = best - min(got.values())
                    if got[P[f]] < best:
                        P[f] = max(got, key=got.get)
            self.check_limits(D, P)
        self.P = P
        return P

    def check_limits(self, D, P):
        """Two limits every company sets for itself, settled by its approved contracts. More errors than usual ask for one level more:
        the median can be a point off, and only steps with many runs count, because their rate is exact. And a long wait is a deadline risk."""
        rows = [(self.step_of[k], b) for k, b in D[4].items() if k in self.step_of and self.step_of[k].logs]
        exact = [(s, b["level"]) for s, b in rows if "level" in b and (s.level or 0) >= 300]
        waits = [(s, "deadline_risk" in b["triggers"]) for s, b in rows if "triggers" in b]
        mine = lambda s: self.contract(s, P, "augment")

        def settle(limit, options, right):
            count = []
            for x in options:
                setattr(self, limit, x)
                count.append(right())
            setattr(self, limit, options[count.index(max(count))])

        around = [round(self.usual_error + x, 2) for x in (0, -0.01, 0.01)]
        settle("usual_error", around, lambda: sum(mine(s)["level"] == level for s, level in exact))
        settle("long_wait", (24, 48, 12), lambda: sum(("deadline_risk" in mine(s)["triggers"]) == t for s, t in waits))

    # Job 2
    def rank_parts(self, s):
        W = [0, 1, 4, 12, 30, 60]
        return [
            LEVELS.index(s.level) / 4 if s.level else 0.45,
            ((s.err if s.err is not None else 0.15) - 0.01) / 0.29,
            min(3, [0, 1, 2, 2, 3][min(4, s.complaint)]) / 3,
            float(s.rekey),
            (s.miss + s.differ) / self.most,
            W.index(min(W, key=lambda q: abs(q - s.wait))) / 5,
            (s.amend if s.amend is not None else 0.2) / 0.4,
            min(3, s.stuck) / 3,
        ]

    def sponsors(self):
        """The weight profile of each department, and the most variation any step has, that best reproduce last year's approved scores.
        A department without any approved score gets the average of the known profiles."""
        co, profiles = self.co, list(self.m["sponsor"].values())
        seen = max((s.miss + s.differ for s in self.ev.steps.values()), default=1) or 1
        past = {r["src"]: r["score"] for r in co.approved[2]}
        known = defaultdict(list)
        for s in self.ev.steps.values():
            score = next((past[x] for x in s.src if x in past), None)
            if score is not None:
                known[co.procs[s.pid]["dept"]].append((s, score))

        def miss(weights, dept, most):
            self.most = most
            return math.fsum(abs(dot(weights, self.rank_parts(s)) - score) for s, score in known[dept])

        self.most = seen
        if known:
            self.most = min(
                range(seen, seen + 4), key=lambda m: math.fsum(min(miss(w, d, m) for w in profiles) for d in known)
            )
        most, given = self.most, dict(co.given["2m"] or {}).get("weights", {})
        average = [math.fsum(column) / len(profiles) for column in zip(*profiles)]
        self.W = {}
        for d in co.depts:
            fitted = min(profiles, key=lambda w: miss(w, d, most)) if known[d] else average
            self.W[d] = given.get(d, fitted)
        self.most = most
        return self.W

    def heat(self, s):
        return dot(self.W[self.co.procs[s.pid]["dept"]], self.rank_parts(s))

    def solve(self):
        """All live, review and history steps, so the draft judge can use the same answers."""
        self.learn()
        self.sponsors()
        g3 = {r["src"]: r for r in self.co.given[3]}
        g4 = {r["src"]: r for r in self.co.given[4]}
        self.j3, self.j4, self.j5 = {}, {}, {}
        for k, s in self.ev.steps.items():
            a = next((g3[x] for x in s.src if x in g3), None)
            d = {"keep": a["keep"], "mode": a["mode"]} if a else self.decide(s, self.P)
            self.j3[k] = d
            b = next((g4[x] for x in s.src if x in g4), None)
            c = {f: v for f, v in b.items() if f != "src"} if b else self.contract(s, self.P, d["mode"])
            self.j4[k] = c
            if d["mode"] != "humanize":
                self.j5[k] = self.slot(s, self.P, c)

    def questions(self, live):
        """What to ask the approver: [(job, step)]. An asked row costs half its points, so only two things are worth it.
        Job 3: steps kept or dropped by a preference that no approval has shown. Job 5: which agent takes a step that only
        the model's reading of a rule keeps for a person; if the reading is right there is no such row and the question is free."""
        other = lambda f: next((v for v, _ in self.m["prior"][f] if v != self.P[f]), self.P[f])
        unknown = [{**self.P, f: other(f)} for f in FLAGS if not self.support.get(f)]
        keep = lambda s, P: self.decide(s, P)["keep"]
        doubt = [s for s in live if any(keep(s, P) != keep(s, self.P) for P in unknown)]
        alone = [s for s in live if s.reserved and not s.proven and self.j3[s.key]["mode"] == "humanize"]
        return [(3, s) for s in doubt] + [(5, s) for s in alone]

    def automatable(self):
        """The share of each process's time that software can do alone."""
        time, alone = defaultdict(float), defaultdict(float)
        for s in self.ev.steps.values():
            minutes = (s.level or 300) * s.mins  # the middle volume: a rare very large one would distort a share
            time[s.pid] += minutes
            if self.j3[s.key]["keep"] and self.j3[s.key]["mode"] == "automate":
                alone[s.pid] += minutes
        return {p: round(alone[p] / time[p], 4) if time[p] else 0.0 for p in self.co.procs}
