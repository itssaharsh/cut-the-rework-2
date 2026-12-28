"""One row per real step: what the checklists, logs, notes and rules together say about it. Job 1 is read straight off this table."""

from collections import Counter, defaultdict

from .reader import Reader


class Step:
    def __init__(self, key):
        self.key = key
        self.src = []
        self.logs = []
        self.stuck = self.complaint = 0
        self.control = self.reserved = False
        self.proven = False  # a past approval, not only the model, says that this step is reserved to a person
        self.exception = set()
        self.instr = Counter()
        self.habit = set()


class Evidence:
    def __init__(self, co, model):
        self.co = co
        self.rd = Reader(co, model)
        lex = self.rd.lex
        self.own()
        self.facts = [(n, self.rd.facts(n)) for n in co.notes]
        logs = defaultdict(list)
        for x in co.logs:
            x["step"] = lex.step(x["label"])
            logs[(x["entity"], x["pid"], x["step"])].append(x)
        self.rows, self.steps = {}, {}
        prev = {}
        lines = Counter((r["entity"], r["pid"], lex.step(r["name"])) for r in co.checks)
        for r in sorted(co.checks, key=lambda r: (r["entity"], r["order"])):
            c = lex.step(r["name"])
            L = logs.get((r["entity"], r["pid"], c), [])
            if not sum(x["runs"] for x in L):
                continue
            if lines[(r["entity"], r["pid"], c)] > 1 and self.kind(r["instruction"]) == "routine":
                continue  # the same step listed twice in one entity: the routine line is a dead copy
            self.add(r["src"], r["pid"], r["entity"], c, L, r["stated_owner"], prev, self.kind(r["instruction"]))
        for n, f in self.facts:
            if f["kind"] == "unwritten" and None not in f["step"]:
                L = [x for x in co.logs if x["pid"] == f["pid"] and x["step"] == f["step"]]
                self.add(
                    n["nid"],
                    f["pid"],
                    n["entity"],
                    f["step"],
                    [x for x in L if x["entity"] == n["entity"]] or L,
                    f["role"],
                    None,
                    None,
                )
        self.rules = [(r, self.rd.facts(r)) for r in co.rules]
        self.sla, self.policy = {}, {}
        for r, f in self.rules:
            if f["kind"] == "sla":
                self.sla[f["obj"]] = f["hours"]
            elif f["kind"] == "policy":
                self.policy[(f["dept"], f["family"])] = f["role"]
            elif (f["pid"], f["step"]) in self.steps:
                s = self.steps[(f["pid"], f["step"])]
                setattr(s, f["kind"], True)
                s.proven |= f["kind"] == "reserved" and ("rule", self.rd.mask(r["text"])) in self.rd.ask.past
        for n, f in self.facts:
            s = self.steps.get((f["pid"], f["step"]))
            if not s:
                continue
            if f["kind"] in ("stuck", "complaint"):
                setattr(s, f["kind"], getattr(s, f["kind"]) + 1)
            elif f["kind"] in ("exception", "habit"):
                getattr(s, f["kind"]).add(f["entity"])

    def own(self):
        """Sentences from last year's approved work, labelled by what the approver decided about their step."""
        co, rd = self.co, self.rd
        past = {r["src"] for r in co.approved[1] + co.given[1]}
        j3 = {r["src"]: r for r in co.approved[3] + co.given[3]}
        j4 = {r["src"]: r for r in co.approved[4] + co.given[4]}
        if not past:
            return
        pids = {r["process"] for r in co.approved[1] + co.given[1]}
        T = defaultdict(list)
        at = {}
        for r in co.checks:
            if r["src"] in j3:
                at.setdefault((r["pid"], rd.lex.step(r["name"])), r["src"])
        for r in co.checks:
            s = r["src"]
            a, b = j3.get(s), j4.get(s) or {}
            if r["pid"] not in pids:
                continue
            y = (
                "routine"
                if s not in past
                else "clear"
                if a and a["mode"] == "automate"
                else "judge"
                if b.get("evidence") in ("observed", "certified") and "missing_evidence" not in b["triggers"]
                else None
            )
            if y:
                T["instruction"].append((rd.mask(r["instruction"]), y))
        rules = [(r, rd.facts(r)) for r in co.rules if r["source"] == "regulation"]
        sentences = Counter((f["pid"], f["step"]) for _, f in rules)
        for r, f in rules:
            s = at.get((f["pid"], f["step"]))
            if not s:
                continue
            b = j4.get(s) or {}
            money = "amount_over_limit" in b.get("triggers", []) and b.get("limit", 0) > 0
            if j3[s]["mode"] != "humanize":
                T["rule"].append((rd.mask(r["text"]), "control"))
            elif sentences[(f["pid"], f["step"])] == 1 and not money:  # else a person may be kept for another reason
                T["rule"].append((rd.mask(r["text"]), "reserved"))
        for k, v in T.items():
            rd.ask.learn(k, v)

    def kind(self, instruction):
        """clear, judge or routine."""
        return self.rd.ask("instruction", self.rd.mask(instruction))

    def add(self, src, pid, entity, c, L, stated, prev, instr):
        co = self.co
        s = self.steps.setdefault((pid, c), Step((pid, c)))
        live = [x for x in L if x["runs"]]
        top = max(live, key=lambda x: (not x["manual"], x["runs"])) if live else None
        own = (top and top["perf"]) or stated
        tags = []
        if top and top["appr"]:
            tags.append("approval")
        if len({x["sys"] for x in live}) > 1:
            tags.append("rekey")
        if prev is not None:
            k = (pid, entity)
            if k in prev and co.roles[prev[k]]["dept"] != co.roles[own]["dept"]:
                tags.append("handoff")
            prev[k] = own
        self.rows[src] = {
            "src": src,
            "process": pid,
            "group": f"{pid}|{c[0]}|{c[1]}",
            "owner": own,
            "reviewer": top["appr"] if top else None,
            "system": top["sys"] if top else "PAPER",
            "tags": sorted(tags),
        }
        s.src.append(src)
        s.logs += [x for x in live if x not in s.logs]
        if instr:
            s.instr[instr] += 1
