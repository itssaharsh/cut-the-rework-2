"""Job 8. Apply each month's records to the same company model, solve again, and send only the rows whose answer moved."""

import copy


def snapshot(w, st):
    """Fresh answers for every live step and request, straight from the current state."""
    out = {"3": {}, "4": {}, "5": {}, "6": {}}
    co = w.co
    for k, s in w.ev.steps.items():
        if co.procs[s.pid]["kind"] != "live":
            continue
        d = w.decide(s, w.P)
        out["3"][k] = {"keep": d["keep"], "mode": d["mode"]}
        if not d["keep"]:
            continue
        c = w.contract(s, w.P, d["mode"])
        out["4"][k] = c
        if d["mode"] != "humanize":
            out["5"][k] = w.slot(s, w.P, c)
    for rid, q in co.requests.items():
        if q["kind"] == "live":
            out["6"][rid] = {k: v for k, v in st.fill(q, st.kind[q["dept"]]).items() if k != "rid"}
    return out


class Changes:
    def __init__(self, w, st):
        self.w, self.st, self.co, self.rd = w, st, w.co, w.ev.rd

    def apply(self, e):
        """Update the model with one record. True when the record is of a kind that can change what is correct."""
        w, co = self.w, self.co
        kind, rest = e["type"], {k: v for k, v in e.items() if k != "type"}
        if kind == "person":
            co.people[e["id"]] = rest
            co.person_of.setdefault(e["name"], []).append(e["id"])
        elif kind == "person_context":
            co.style[e["id"]] = rest
        elif kind == "agent_update":
            w.systems[e["aid"]].add(e["adds_system"])
        elif kind == "agent_log":
            return self.count_runs(e)
        else:
            return self.hear(self.rd.facts(e))
        return False

    def count_runs(self, e):
        """Add an agent's new runs. True when they cost the agent our trust in this kind of work."""
        w, key = self.w, (e["aid"], e["family"])
        t = w.tally.setdefault(key, [0, 0])
        t[0] += e["errors"]
        t[1] += e["runs"]
        was = w.trust.get(key, True)
        w.trust[key] = t[0] / max(1, t[1]) <= 0.15
        return was and not w.trust[key]

    def hear(self, f):
        """A fact read from a sentence."""
        w, st, co = self.w, self.st, self.co
        k = f["kind"]
        st.hear(f)
        if k == "leaving":
            for p in co.person_of.get(f["person"], []):
                w.leaving[p] = f["month"]
                st.gone[p] = 0  # out of every team that is still open, not only of work that runs past that month
            w.head = {d: w.boss(d) for d in co.depts}
        elif k == "clearance":
            for p in co.person_of.get(f["person"], []):
                co.people[p] = {**co.people[p], "clearance": 0}
        elif k == "reserved":
            s = w.ev.steps.get((f["pid"], f["step"]))
            if s:
                s.reserved = True
        elif k == "surge":
            q = co.requests[f["rid"]]
            co.requests[f["rid"]] = {**q, "n": next((n for n in f["nums"] if n != q["n"]), q["n"])}
        elif k == "approver" and f["style"]:
            st.kind[f["dept"]] = {f["style"]: 1.0}
        elif k == "system":
            for s in w.ev.steps.values():
                if s.sysid == f["old"]:
                    s.sysid = f["new"]
        elif k == "fold":
            self.fold(f["old"], f["new"])
        return k in ("leaving", "clearance", "reserved", "surge", "approver", "system", "fold", "merger")

    def fold(self, old, new):
        """One role is folded into another: its steps, policies, headships and people move over. The people keep their grade."""
        w, co = self.w, self.co
        moved = lambda role: new if role == old else role
        for s in w.ev.steps.values():
            s.owner, s.approver = moved(s.owner), moved(s.approver)
        w.ev.policy = {x: moved(r) for x, r in w.ev.policy.items()}
        w.head = {d: moved(r) for d, r in w.head.items()}
        for i, p in co.people.items():
            if p["role"] == old:
                co.people[i] = {**p, "role": new}


def new_row(job, before, now, handed_in):
    """The row to send for one step whose answer moved, or None. Fields that did not move keep what was handed in before."""
    if now is None:
        return {"agent": "NONE", "reads": [], "capsule": []} if job == "5" else None
    if before is None or handed_in is None:
        return now
    return {**handed_in, **{f: v for f, v in now.items() if before.get(f) != v}}


def run(w, st, base):
    """Month by month: {month: {job: {key: row}}}, the stop calls, and which records are of a kind that matters. Without base only the last is worked out."""
    ch = Changes(w, st)
    before = snapshot(w, st) if base else None
    held = {k: {r["agent"]} for k, r in before["5"].items()} if base else {}  # every agent a step has had so far
    state = copy.deepcopy(base)
    out, stops, matter = {}, {}, {}
    for m in range(1, 7):
        failing = {key for key, ok in w.trust.items() if not ok}
        for i, e in enumerate(w.co.events.get(m, []), 1):
            matter[f"m{m}#{i}"] = ch.apply(e)
        if not base:
            continue
        now = snapshot(w, st)
        up = out[m] = {j: {} for j in "3456"}
        lost = {key for key, ok in w.trust.items() if not ok} - failing
        steps = [(w.ev.steps[k], agents) for k, agents in held.items()]
        stops[m] = [(s.key, w.head[s.dept]) for s, agents in steps if any((a, s.family) in lost for a in agents)]
        for j in "3456":
            for k in {**before[j], **now[j]}:
                a, b = before[j].get(k), now[j].get(k)
                if a == b:
                    continue
                row = new_row(j, a, b, state[j].get(k))
                if row is not None:
                    up[j][k] = state[j][k] = row
        for k, r in now["5"].items():
            held.setdefault(k, set()).add(r["agent"])
        before = now
    return out, stops, matter
