"""Job 6. Exact gates, then a ranking whose weights depend on the kind of approver, inferred from that approver's past teams."""
import datetime as dt
from collections import defaultdict
from .company import pdate

EV = {"self": 0, "observed": 1, "certified": 2}; NEED = {"any": 0, "observed": 1, "certified": 2}; DAY0 = dt.date(2027, 1, 4)


class People:
    """What the notes say about each person, on top of the record."""
    weights = {"pm": (25, 45, 8, 15), "wfm": (25, 25, 8, 15), "hr": (25, 25, 20, 15), "tech": (45, 25, 8, 15)}  # evidence, task fit, development, team fit

    def __init__(self, ev):
        co = self.co = ev.co; self.true, self.no, self.gone, self.waive = {}, defaultdict(set), {}, set()
        for _, f in ev.facts: self.hear(f)

    def hear(self, f):
        k = f["kind"]; who = self.co.person_of.get(f["person"], []) if f["person"] else []
        if k == "capacity": self.true[f["person"]] = f["hours"]
        elif k == "refusal": self.no[f["person"]].add(f["family"])
        elif k == "leaving": self.gone.update({p: f["month"] for p in who})
        elif k == "waiver": self.waive |= {(p, f["rid"]) for p in who}

    def gate(self, p, q):
        """The first gate this person fails, or None."""
        f = q["family"]; sk = p["skills"].get(f); start = pdate(q["start"]) or DAY0; end = start + dt.timedelta(weeks=q["weeks"]); c = pdate(p["certificates"].get(f))
        if not sk or sk["level"] < q["level"]: return "skill"
        if EV[sk["evidence"]] < NEED[q["evidence"]]: return "evidence"
        if q["evidence"] == "certified" and (p["id"], q["rid"]) not in self.waive and (c is None or c < end): return "cert"
        if p["free_hours"] < q["hours"]: return "availability"
        if p["clearance"] < q["clearance_min"]: return "clearance"
        if q["site"] and p["site"] != q["site"]: return "site"
        if p["id"] in self.gone and self.gone[p["id"]] <= (end - DAY0).days / 30.4 + 1: return "leaving"
        if self.true.get(p["id"], p["free_hours"]) < q["hours"]: return "capacity_truth"
        if f in self.no[p["id"]]: return "hard_no"
        return None

    def able(self, q): return [p for p in self.co.people.values() if p["dept"] in q["pool"] and self.gate(p, q) is None]

    def fill(self, q, kind):
        """A team, its reviewer, the two flags and the training plan."""
        co = self.co; able = self.able(q); B = {p["id"]: self.base(p, q, kind) for p in able}; team = []; f = q["family"]; best = lambda c, s: max(c, key=lambda p: (s(p), p["id"]))
        while len(team) < min(q["n"], len(able)): team.append(best([p for p in able if p not in team], lambda p: B[p["id"]] + self.blend(p, team, kind)))
        rev = None
        if q["need_reviewer"]:  # a reviewer needs a higher level, no lower grade and a third of the hours
            light = {**q, "hours": .3 * q["hours"]}; top = max([p["grade"] for p in team] or [0])
            c = [p for p in co.people.values() if p["dept"] in q["pool"] and p not in team and self.gate(p, light) is None and p["skills"][f]["level"] > q["level"] and p["grade"] >= top]
            if c: rev = best(c, lambda p: self.base(p, q, kind) + self.blend(p, team, kind) + 20 * min(1, self.true.get(p["id"], p["free_hours"]) / q["hours"]))
        low = lambda p: p["skills"].get(q["preferred_skill"], {"level": 0})["level"]
        return {"rid": q["rid"], "performers": sorted(p["id"] for p in team), "reviewer": rev and rev["id"], "escalate": len(team) < q["n"] or bool(q["need_reviewer"] and not rev) or any((p["id"], q["rid"]) in self.waive for p in team),
                "consult": self.consults(kind) and len({p["entity"] for p in team + [rev] if p}) > 1, "upskill": [{"person": p["id"], "skill": q["preferred_skill"], "weeks": 4 * (2 - low(p))} for p in team if low(p) < 2]}

    def learn(self):
        """Which kind of approver each department has: the one whose ranking best explains that department's past teams."""
        co = self.co; past = {r["rid"]: r for r in co.approved[6]}; votes = defaultdict(lambda: defaultdict(float)); self.kind = {}; self.weights = dict(People.weights)
        for c in co.corrections:
            if c["job"] == 6 and c["key"] not in past:
                v = c["value"] if c["verdict"] == "approve" else c.get("corrected")
                if isinstance(v, list): past[c["key"]] = {"performers": v}
        for r in co.given[6]: past.setdefault(r["rid"], r)
        for rid, r in past.items():
            q = co.requests.get(rid)
            if not q or not r["performers"]: continue
            for k in People.weights: g = self.fill(q, k); votes[q["dept"]][k] += len(set(g["performers"]) & set(r["performers"])) / len(r["performers"]) + ("consult" in r) * (g["consult"] == r["consult"])
        for d in co.depts:  # approvers the past cannot tell apart are averaged
            tied = [k for k in ("pm", "wfm", "hr", "tech") if votes[d][k] == max(votes[d].values(), default=0)]; self.weights[d] = tuple(sum(self.weights[k][i] for k in tied) / len(tied) for i in range(4))
            self.kind[d] = tied[0] if len(tied) == 1 else d

    def consults(self, kind): return kind == "hr"

    def base(self, p, q, kind):
        """The part of the score that does not depend on the rest of the team."""
        co = self.co; f = q["family"]; sk = p["skills"][f]; pref = p["skills"].get(q["preferred_skill"], {"level": 0})["level"]; st = co.style.get(p["id"], {}); goal = st.get("development_goal")
        w = self.weights[kind]; fit = (co.fit or {}).get("task_fit", {}).get(st.get("work_style"), {}).get(f, .5); hours = self.true.get(p["id"], p["free_hours"])
        return (40 * min(1, (sk["level"] - q["level"] + 1) / 2) + 15 * pref / 5 + 15 * min(1, p["years_in_dept"].get(q["dept"], 0) / 5) + 10 * p["track_record"] + 20 * min(1, hours / q["hours"] / 1.5)
                + w[0] * (.35, .7, 1)[EV[sk["evidence"]]] * sk["level"] / 5 + w[1] * fit + w[2] * (1 if goal == f else .5 if goal == q["preferred_skill"] else 0))

    def blend(self, p, team, kind):
        """How well this person works with those already chosen."""
        co = self.co; tf = (co.fit or {}).get("team_fit", {}); a = co.style.get(p["id"], {}).get("work_style"); v = [tf.get(a, {}).get(co.style.get(m["id"], {}).get("work_style"), .5) for m in team]
        return self.weights[kind][3] * sum(v) / len(v) if v else 0.0
