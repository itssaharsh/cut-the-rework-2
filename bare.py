"""The untrained/ arm: the same published model with plain instructions and the output format, and nothing else.
python bare.py --data <folder of companies> --out <folder>

This model takes no instruction in words: it says how far a text supports a statement. So the instruction for a field is its list of statements, one per possible answer,
and the statement the record supports most is the answer. The wording is the first one written, never tuned. A task sentence in front of each record made it worse
on two training companies (real steps found: 23% with it, 70% and 91% without), so it is left out.
No examples, no links between files, no rules, no simulator. What it cannot do this way stays empty: upskilling plans, the monthly changes of Job 8, steps found only in notes."""

import argparse
import os
import time

from rework.company import rd, wr
from rework.encoder import ENCODER

MODE = {
    "automate": "Software should do this step alone.",
    "augment": "A person should do this step with help from software.",
    "humanize": "Only a person may do this step.",
}
AUTONOMY = [
    "The software may do nothing alone.",
    "The software may only prepare the work.",
    "The software may do the work and a person checks it.",
    "The software may do the work alone.",
]
EVIDENCE = {
    "any": "Any evidence of the skill is enough.",
    "observed": "The skill must have been observed at work.",
    "certified": "The skill must be certified.",
}
WEIGHTS = [
    "volume",
    "errors",
    "complaints",
    "typing data twice",
    "differences between units",
    "waiting for approval",
    "changes after the fact",
    "what employees say",
]
GATES = [
    "skill",
    "evidence",
    "cert",
    "availability",
    "clearance",
    "site",
    "leaving",
    "capacity_truth",
    "hard_no",
    "better_fit",
]


def ask(questions):
    """[(record, [statement, ...])] in, one list of scores per question out."""
    pairs = sorted(
        {(record, s) for record, statements in questions for s in statements}, key=lambda p: len(p[0]) + len(p[1])
    )
    score = {}
    for i in range(0, len(pairs), 32):
        score.update(zip(pairs[i : i + 32], ENCODER.score(pairs[i : i + 32])))
    return [[score[(record, s)] for s in statements] for record, statements in questions]


def best(options, scores):
    return max(zip(scores, range(len(options))), key=lambda x: (x[0], -x[1]))[1]


class Bare:
    def __init__(self, path):
        self.path, self.c = path, rd(f"{path}/company.json")
        read = lambda name: rd(f"{path}/{name}.jsonl") if os.path.exists(f"{path}/{name}.jsonl") else []
        self.procs = {p["pid"]: p for p in read("processes")}
        self.steps = {r["src"]: r for r in read("checklists")}
        self.people, self.agents, self.items = (
            read("people"),
            read("agents"),
            read("context_items") + read("context/human/presentation_items"),
        )
        self.requests, self.drafts = {r["rid"]: r for r in read("requests")}, read("planted/drafts")
        self.style = {r["id"]: r for r in read("context/human/people_context")}
        self.title = {r["id"]: r["title"] for r in self.c["roles"]}
        self.dept = {d["id"]: d["name"] for d in self.c["depts"]}

    def options(self, job, field, src):
        """The possible answers for one field of one step, each with the statement that speaks for it."""
        roles = [r["id"] for r in self.c["roles"] if r["dept"] == self.procs[self.steps[src]["pid"]]["dept"]]
        words = lambda x: x.replace("_", " ")
        return {
            (1, "reviewer"): lambda: (
                [(None, "Nobody reviews this step.")] + [(r, f"The {self.title[r]} reviews this step.") for r in roles]
            ),
            (1, "owner"): lambda: [(r, f"The {self.title[r]} owns this step.") for r in roles],
            (1, "system"): lambda: [(s["id"], f"This step is done in {s['name']}.") for s in self.c["systems"]],
            (3, "mode"): lambda: list(MODE.items()),
            (4, "performer"): lambda: [
                ("AGENT", "Software does this step."),
                (self.steps[src]["stated_owner"], "A person does this step."),
            ],
            (4, "reviewer"): lambda: (
                [("NONE", "Nobody reviews this step.")]
                + [(r, f"The {self.title[r]} reviews this step.") for r in roles]
            ),
            (4, "escalation"): lambda: [(r, f"Problems go to the {self.title[r]}.") for r in roles],
            (4, "autonomy"): lambda: list(enumerate(AUTONOMY)),
            (4, "limit"): lambda: [
                (0, "This step is not an approval."),
                (24, "This approval must be given within 24 hours."),
                (48, "This approval must be given within 48 hours."),
            ],
            (4, "skill"): lambda: [(f, f"This step is about {words(f)}.") for f in self.c["families"]],
            (4, "level"): lambda: [(n, f"This step needs skill level {n} of 5.") for n in (2, 3, 4, 5)],
            (4, "evidence"): lambda: list(EVIDENCE.items()),
            (5, "agent"): lambda: (
                [("NEW", "No agent on the list can do this step.")]
                + [(a["aid"], f"This step is about {' or '.join(map(words, a['claims']))}.") for a in self.agents]
            ),
        }[(job, field)]()

    def record(self, src):
        r = self.steps[src]
        return f"Process: {self.procs[r['pid']]['name']}. Step: {r['name']}. Instruction: {r['instruction']} Owner: {self.title.get(r['stated_owner'], r['stated_owner'])}."

    def pick(self, job, fields, sources):
        """{src: {field: answer}}"""
        keys = [(s, f) for s in sources for f in fields]
        options = [self.options(job, f, s) for s, f in keys]
        out = {s: {} for s in sources}
        for (s, f), o, x in zip(
            keys, options, ask([(self.record(s), [t for _, t in o]) for (s, _), o in zip(keys, options)])
        ):
            out[s][f] = o[best(o, x)][0]
        return out

    def yes(self, job, statements, sources):
        """{src: [score of each statement]}"""
        return dict(zip(sources, ask([(self.record(s), statements) for s in sources])))

    def rows(self, kinds):
        return [s for s, r in self.steps.items() if self.procs[r["pid"]]["kind"] in kinds]

    # one method per job
    def job1(self, sources):
        real = self.yes(
            1,
            [
                "This is a real step of the process.",
                "This step is an approval.",
                "Data is typed in again by hand in this step.",
                "The work is handed over to another team in this step.",
            ],
            sources,
        )
        sources = [s for s in sources if real[s][0] > 0]
        chosen = self.pick(1, ["reviewer", "system"], sources)
        return [
            {
                "src": s,
                "process": self.steps[s]["pid"],
                "group": self.steps[s]["name"].lower(),
                "owner": self.steps[s]["stated_owner"],
                **chosen[s],
                "tags": [t for t, x in zip(("approval", "rekey", "handoff"), real[s][1:]) if x > 0],
            }
            for s in sources
        ]

    def job2(self, sources):
        return {s: x[0] for s, x in self.yes(2, ["A change here pays back a lot."], sources).items()}

    def job2_meta(self):
        import math

        w = ask(
            [
                (f"Department: {d}.", [f"The sponsor of this department cares most about {x}." for x in WEIGHTS])
                for d in self.dept.values()
            ]
        )
        weights = {d: [math.exp(v) / sum(map(math.exp, x)) for v in x] for d, x in zip(self.dept, w)}
        live = [p for p in self.procs if self.procs[p]["kind"] == "live"]
        a = ask([(f"Process: {self.procs[p]['name']}.", ["Software can do most of this process."]) for p in live])
        return {"weights": weights, "automatable": {p: 1 / (1 + math.exp(-x[0])) for p, x in zip(live, a)}}

    def job3(self, sources):
        x = self.yes(
            3, ["This step should be dropped.", "The law requires this unit to do the step its own way."], sources
        )
        mode = self.pick(3, ["mode"], sources)
        return [{"src": s, "keep": x[s][0] <= 0, "mode": mode[s]["mode"], "exception": x[s][1] > 0} for s in sources]

    def job4(self, sources):
        chosen = self.pick(
            4, ["performer", "reviewer", "escalation", "autonomy", "limit", "skill", "level", "evidence"], sources
        )
        codes = self.c["triggers"]
        on = self.yes(4, [f"There is a risk of {t.replace('_', ' ')} in this step." for t in codes], sources)
        return [{"src": s, **chosen[s], "triggers": [t for t, x in zip(codes, on[s]) if x > 0]} for s in sources]

    def job5(self, sources):
        domains = self.c["data_domains"]
        agent, reads = (
            self.pick(5, ["agent"], sources),
            self.yes(5, [f"This step needs {d.replace('_', ' ')} data." for d in domains], sources),
        )
        procs = sorted({self.steps[s]["pid"] for s in sources})
        need = dict(
            zip(
                procs,
                ask(
                    [
                        (
                            f"Process: {self.procs[p]['name']}. Department: {self.dept[self.procs[p]['dept']]}.",
                            [f"This note is needed: {i['text']}" for i in self.items],
                        )
                        for p in procs
                    ]
                ),
            )
        )
        return [
            {
                "src": s,
                **agent[s],
                "reads": [d for d, x in zip(domains, reads[s]) if x > 0],
                "capsule": [i["cid"] for i, x in zip(self.items, need[self.steps[s]["pid"]]) if x > 0],
            }
            for s in sources
        ]

    def job6(self, ids):
        out = []
        for q in (self.requests[i] for i in ids):
            text = f"Request: {say({k: v for k, v in q.items() if k not in ('rid', 'kind')})}"
            pool = [p for p in self.people if p["dept"] in q["pool"]]
            x = ask(
                [
                    (
                        f"{text} Person: {say({k: v for k, v in {**p, **self.style.get(p['id'], {})}.items() if k not in ('id', 'name')})}",
                        ["This person should do the work.", "This person should review the work."],
                    )
                    for p in pool
                ]
            )
            team = [p["id"] for p, _ in sorted(zip(pool, x), key=lambda t: -t[1][0])[: q["n"]]]
            reviewer = (
                max(((s[1], p["id"]) for p, s in zip(pool, x) if p["id"] not in team), default=(0, None))[1]
                if q["need_reviewer"]
                else None
            )
            flags = ask(
                [
                    (
                        text,
                        [
                            "Nobody can do this work, so it must be escalated.",
                            "Another department must be asked first.",
                        ],
                    )
                ]
            )[0]
            out.append(
                {
                    "rid": q["rid"],
                    "performers": sorted(team),
                    "reviewer": reviewer,
                    "escalate": flags[0] > 0,
                    "consult": flags[1] > 0,
                    "upskill": [],
                }
            )
        return out

    def job7(self):
        live = [p for p in self.procs if self.procs[p]["kind"] == "live"]
        text = lambda p: f"Process: {self.procs[p]['name']}. Department: {self.dept[self.procs[p]['dept']]}."
        x = ask(
            [
                (
                    text(p),
                    ["This process should go first, as a trial."]
                    + [f"This process should start in month {m}." for m in range(1, 13)],
                )
                for p in live
            ]
        )
        waves = {}
        for p, s in zip(live, x):
            waves.setdefault(str(1 + best(s[1:], s[1:])), []).append(p)
        company = f"Support staff: {self.c['support_staff']}. Front-line staff: {self.c['front_line']}. Share of work done again today: {self.c['current_rework_rate']:.0%}."
        grid = [i / 20 for i in range(1, 60)], [i / 100 for i in range(1, 30)], [i / 20 for i in range(1, 21)]
        says = [
            "After twelve months there are {:.2f} support staff for each front-line employee.",
            "After twelve months {:.0%} of the work is done again.",
            "After twelve months {:.0%} of the plan has been adopted.",
        ]
        f = [g[best(g, ask([(company, [s.format(v) for v in g])])[0])] for g, s in zip(grid, says)]
        return {
            "pilot": live[max(range(len(live)), key=lambda i: x[i][0])],
            "waves": waves,
            "forecast": dict(zip(("ratio", "rework", "adoption"), f)),
        }

    def planted(self):
        """A draft is approved when it is the model's own answer; otherwise it goes back with that answer."""
        mine = {}
        for job in (1, 3, 4, 5):
            for field in {d["field"] for d in self.drafts if d["job"] == job} - {"real"}:
                keys = sorted(
                    {
                        d["key"]
                        for d in self.drafts
                        if d["job"] == job and d["field"] == field and d["key"] in self.steps
                    }
                )
                mine.update({(job, field, s): v[field] for s, v in self.pick(job, [field], keys).items()})
        return [{"did": d["did"], **self.judge(d, mine)} for d in self.drafts]

    def judge(self, d, mine):
        job, field, key, value = d["job"], d["field"], d["key"], d["value"]
        if job == 6:
            own = self.job6([key])[0]
            if sorted(own["performers"]) == sorted(value):
                return {"verdict": "approve", "corrected": None}
            x = ask(
                [
                    (
                        f"Request: {say(self.requests[key])}",
                        [f"The wrong person was chosen because of {g.replace('_', ' ')}." for g in GATES],
                    )
                ]
            )[0]
            return {"verdict": "send_back", "corrected": GATES[best(GATES, x)]}
        if job == 1 and field == "real":
            own = self.yes(1, ["This is a real step of the process."], [key])[key][0] > 0 if key in self.steps else True
        elif job == 2:
            x = self.job2([k for k in key if k in self.steps])
            own = max(x, key=x.get) if x else value
        elif job == 7 and field == "can_be_pilot":
            own = (
                ask([(f"Process: {self.procs[key]['name']}.", ["This process should go first, as a trial."])])[0][0] > 0
            )
        elif job == 7:
            n = [1, 2, 3, 4]
            own = n[
                best(
                    n,
                    ask(
                        [
                            (
                                "The change of the company is planned over twelve months.",
                                [f"At most {i} regulated processes may start in one month." for i in n],
                            )
                        ]
                    )[0],
                )
            ]
        elif job == 8:
            month, line = key[1:].split("#")
            r = rd(f"{self.path}/events/m{month}.jsonl")[int(line) - 1]
            own = ask([(f"New record: {say(r)}", ["This record changes what is correct."])])[0][0] > 0
        else:
            own = mine.get((job, field, key), value)
        return {"verdict": "approve", "corrected": None} if own == value else {"verdict": "send_back", "corrected": own}


def say(record):
    """One record as plain text."""
    if isinstance(record, dict):
        return "; ".join(f"{k.replace('_', ' ')} {say(v)}" for k, v in record.items())
    return ", ".join(map(say, record)) if isinstance(record, list) else str(record).replace("_", " ")


def solve(path, out):
    b = Bare(path)
    jobs, live = b.c["score_jobs"], b.rows(["live"])
    if 1 in jobs:
        wr(f"{out}/job1.jsonl", b.job1(b.rows(["live", "review"])))
    if 2 in jobs:
        wr(f"{out}/job2.jsonl", [{"src": s, "score": round(x, 4)} for s, x in b.job2(live).items()])
        wr(f"{out}/job2_meta.json", b.job2_meta())
    three = {r["src"]: r for r in rd(f"{path}/given/job3.jsonl")} if os.path.exists(f"{path}/given/job3.jsonl") else {}
    if 3 in jobs:
        rows = b.job3(live)
        wr(f"{out}/job3.jsonl", rows)
        three = {r["src"]: r for r in rows}
    kept = [s for s in live if three.get(s, {"keep": True})["keep"]]
    if 4 in jobs:
        wr(f"{out}/job4.jsonl", b.job4(kept))
    if 5 in jobs:
        wr(f"{out}/job5.jsonl", b.job5([s for s in kept if three.get(s, {"mode": None})["mode"] != "humanize"]))
    if 6 in jobs:
        wr(f"{out}/job6.jsonl", b.job6([i for i, q in b.requests.items() if q["kind"] == "live"]))
    if 7 in jobs:
        wr(f"{out}/job7.json", b.job7())
    if 8 in jobs:
        wr(f"{out}/job8/m1/stop.jsonl", [])  # no calls; git does not keep an empty folder
    wr(f"{out}/planted.jsonl", b.planted())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ENCODER.load()
    ENCODER.net = ENCODER.net.to(
        ENCODER.torch.bfloat16
    )  # about four times faster on a processor, scores move by .03 at most
    for name in sorted(x for x in os.listdir(a.data) if os.path.isdir(f"{a.data}/{x}")):
        begun, tokens = time.time(), ENCODER.tokens
        solve(f"{a.data}/{name}", f"{a.out}/{name}")
        print(name, f"{time.time() - begun:.0f} s, {ENCODER.tokens - tokens} tokens", flush=True)
