"""Job 6. Exact gates, then a ranking whose weights depend on the kind of approver, inferred from that approver's past teams."""

import datetime as dt
import math
from collections import defaultdict

EV = {"self": 0, "observed": 1, "certified": 2}
NEED = {"any": 0, "observed": 1, "certified": 2}
DAY0 = dt.date(2027, 1, 4)


class People:
    """What the notes say about each person, on top of the record."""

    weights = {
        "pm": (25, 45, 9, 15, 20),
        "wfm": (25, 25, 9, 15, 40),
        "hr": (25, 25, 21, 15, 20),
        "tech": (45, 25, 9, 15, 20),
    }  # evidence, task fit, development, team fit, true capacity

    def __init__(self, ev):
        self.co = ev.co
        self.true, self.no, self.gone, self.waive = {}, defaultdict(set), {}, set()
        for _, f in ev.facts:
            self.hear(f)

    def hear(self, f):
        k = f["kind"]
        who = self.co.person_of.get(f["person"], []) if f["person"] else []
        if k == "capacity":
            self.true[f["person"]] = f["hours"]
        elif k == "refusal":
            self.no[f["person"]].add(f["family"])
        elif k == "leaving":
            self.gone.update({p: f["month"] for p in who})
        elif k == "waiver":
            self.waive |= {(p, f["rid"]) for p in who}

    def gate(self, p, q, review=False):
        """The first gate this person fails, or None. A reviewer is held to the recorded hours only, a third of them."""
        f = q["family"]
        sk = p["skills"].get(f)
        end = (q["start"] or DAY0) + dt.timedelta(weeks=q["weeks"])
        c = p["certificates"].get(f)
        if not sk or sk["level"] < q["level"]:
            return "skill"
        if EV[sk["evidence"]] < NEED[q["evidence"]]:
            return "evidence"
        if q["evidence"] == "certified" and (p["id"], q["rid"]) not in self.waive and (c is None or c < end):
            return "cert"
        if p["free_hours"] < q["hours"] * (0.3 if review else 1):
            return "availability"
        if p["clearance"] < q["clearance_min"]:
            return "clearance"
        if q["site"] and p["site"] != q["site"]:
            return "site"
        if p["id"] in self.gone and self.gone[p["id"]] <= (end - DAY0).days / 30.4 + 1:
            return "leaving"
        if not review and self.true.get(p["id"], p["free_hours"]) < q["hours"]:
            return "capacity_truth"
        if f in self.no[p["id"]]:
            return "hard_no"
        return None

    def able(self, q, review=False):
        """Everybody who passes every gate; a reviewer needs a higher level than the work asks for."""
        f, least, pool = q["family"], q["level"] + review, set(q["pool"])
        skilled = [p for p in self.co.people.values() if p["dept"] in pool and f in p["skills"]]
        return [p for p in skilled if p["skills"][f]["level"] >= least and self.gate(p, q, review) is None]

    def fill(self, q, chance):
        """The answer most likely to be approved, given how likely each kind of approver is."""
        able = self.able(q)
        likely = [k for k in chance if chance[k] >= 0.05]
        answers = {k: self.pick(q, k, able) for k in likely}
        people = {k: set(a["performers"]) | {a["reviewer"]} for k, a in answers.items()}
        agree = lambda a, b: (
            2 * (people[a] == people[b] and answers[a]["reviewer"] == answers[b]["reviewer"])
            + len(people[a] & people[b]) / len(people[a] | people[b])
        )
        best = answers[max(likely, key=lambda a: math.fsum(chance[b] * agree(a, b) for b in likely))]
        entities = {self.co.people[i]["entity"] for i in best["performers"] + [best["reviewer"]] if i}
        return {**best, "consult": chance.get("hr", 0) > 0.5 and len(entities) > 1}

    def pick(self, q, kind, able=None):
        """The team, its reviewer, the escalation flag and the training plan this kind of approver would choose."""
        able = self.able(q) if able is None else able
        fixed = {p["id"]: self.base(p, q, kind) for p in able}
        team = []
        while len(team) < min(q["n"], len(able)):
            team.append(
                max(
                    (p for p in able if p not in team),
                    key=lambda p: (fixed[p["id"]] + self.blend(p, team, kind), p["id"]),
                )
            )
        reviewer = self.reviewer(q, kind, team) if q["need_reviewer"] else None
        short = (
            len(team) < q["n"]
            or (q["need_reviewer"] and not reviewer)
            or any((p["id"], q["rid"]) in self.waive for p in team)
        )
        level = lambda p: p["skills"].get(q["preferred_skill"], {"level": 0})["level"]
        upskill = [
            {"person": p["id"], "skill": q["preferred_skill"], "weeks": 4 * (2 - level(p))}
            for p in team
            if level(p) < 2
        ]
        return {
            "rid": q["rid"],
            "performers": sorted(p["id"] for p in team),
            "reviewer": reviewer,
            "escalate": bool(short),
            "upskill": upskill,
        }

    def reviewer(self, q, kind, team):
        """A reviewer needs a higher level that someone has seen, and no lower grade than the team."""
        grade = max([p["grade"] for p in team] or [0])
        fits = [
            p
            for p in self.able(q, review=True)
            if p["grade"] >= grade and p["skills"][q["family"]]["evidence"] != "self" and p not in team
        ]
        spare = lambda p: self.weights[kind][4] * min(1, self.true.get(p["id"], p["free_hours"]) / q["hours"])
        return (
            max(fits, key=lambda p: (self.base(p, q, kind) + self.blend(p, team, kind) + spare(p), p["id"]))["id"]
            if fits
            else None
        )

    def learn(self):
        """How likely each kind of approver is in each department. A kind that would not have chosen an approved team is all but ruled out."""
        co = self.co
        past = {r["rid"]: r for r in co.given[6] + co.approved[6]}
        for c in co.corrections:
            if c["job"] == 6 and c["key"] not in past:
                team = c["value"] if c["verdict"] == "approve" else c.get("corrected")
                if isinstance(team, list):
                    past[c["key"]] = {"performers": team}
        self.kind = {d: dict.fromkeys(self.weights, 1.0) for d in co.depts}
        for rid, row in past.items():
            if rid in co.requests and row["performers"]:
                self.weigh(co.requests[rid], row)
        for d in co.drafts:  # a draft that one of the four kinds would have chosen is a right one, so it counts too
            if d["job"] == 6 and d["key"] not in past:
                self.weigh(co.requests[d["key"]], {"performers": d["value"]})
        for d, chance in self.kind.items():
            total = math.fsum(chance.values())
            self.kind[d] = {k: v / total for k, v in chance.items()}

    def weigh(self, q, row):
        able = self.able(q)
        same = {}
        for k in self.weights:
            mine = self.pick(q, k, able)
            same[k] = mine["performers"] == sorted(row["performers"]) and (
                "reviewer" not in row or mine["reviewer"] == row["reviewer"]
            )
        if any(same.values()):
            for k in same:
                self.kind[q["dept"]][k] *= 0.98 if same[k] else 0.02
        if (
            "consult" in row
            and len({self.co.people[i]["entity"] for i in row["performers"] + [row["reviewer"]] if i}) > 1
        ):
            for k in same:
                self.kind[q["dept"]][k] *= 0.98 if row["consult"] == (k == "hr") else 0.02

    def base(self, p, q, kind):
        """The part of the score that does not depend on the rest of the team. The first five terms are the kit's (baselines/plain_code.py, MIT)."""
        co = self.co
        f = q["family"]
        sk = p["skills"][f]
        pref = p["skills"].get(q["preferred_skill"], {"level": 0})["level"]
        st = co.style.get(p["id"], {})
        goal = st.get("development_goal")
        w = self.weights[kind]
        fit = (co.fit or {}).get("task_fit", {}).get(st.get("work_style"), {}).get(f, 0.5)
        hours = self.true.get(p["id"], p["free_hours"])
        return (
            40 * min(1, (sk["level"] - q["level"] + 1) / 2)
            + 15 * pref / 5
            + 15 * min(1, p["years_in_dept"].get(q["dept"], 0) / 5)
            + 10 * p["track_record"]
            + 20 * min(1, hours / q["hours"] / 1.5)
            + w[0] * (0.3, 0.7, 1)[EV[sk["evidence"]]] * sk["level"] / 5
            + w[1] * fit
            + w[2] * (1 if goal == f else 0.5 if goal == q["preferred_skill"] else 0)
        )

    def blend(self, p, team, kind):
        """How well this person works with those already chosen."""
        co = self.co
        tf = (co.fit or {}).get("team_fit", {})
        a = co.style.get(p["id"], {}).get("work_style")
        v = [tf.get(a, {}).get(co.style.get(m["id"], {}).get("work_style"), 0.5) for m in team]
        return self.weights[kind][3] * math.fsum(v) / len(v) if v else 0.0
