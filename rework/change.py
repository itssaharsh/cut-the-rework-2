"""Job 8. Apply each month's records to the same company model, solve again, and send only the rows whose answer moved."""
import copy
from .evidence import Step


def snapshot(w, st):
    """Fresh answers for every live step and request, straight from the current state."""
    out = {"3": {}, "4": {}, "5": {}, "6": {}}; co = w.co
    for k, s in w.ev.steps.items():
        if co.procs[s.pid]["kind"] != "live": continue
        d = w.decide(s, w.P); out["3"][k] = {"keep": d["keep"], "mode": d["mode"]}
        if not d["keep"]: continue
        c = w.contract(s, w.P, d["mode"]); out["4"][k] = c
        if d["mode"] != "humanize": out["5"][k] = w.slot(s, w.P, c)
    for rid, q in co.requests.items():
        if q["kind"] == "live": out["6"][rid] = {k: v for k, v in st.fill(q, st.kind[q["dept"]]).items() if k != "rid"}
    return out


class Changes:
    def __init__(self, w, st): self.w, self.st, self.co, self.rd = w, st, w.co, w.ev.rd; self.moved = {}

    def apply(self, e):
        """Update the model with one record. True when the record is of a kind that can change what is correct."""
        w, st, co = self.w, self.st, self.co; kind = e["type"]
        if kind == "person":
            p = {k: v for k, v in e.items() if k != "type"}; co.people[p["id"]] = p; co.person_of.setdefault(p["name"], []).append(p["id"]); return False
        if kind == "person_context": co.style[e["id"]] = {k: v for k, v in e.items() if k != "type"}; return False
        if kind == "agent_update": w.systems[e["aid"]].add(e["adds_system"]); return False
        if kind == "agent_log":
            t = w.tally.setdefault((e["aid"], e["family"]), [0, 0]); t[0] += e["errors"]; t[1] += e["runs"]; was = w.trust.get((e["aid"], e["family"]), True); w.trust[(e["aid"], e["family"])] = t[0] / max(1, t[1]) <= .15
            return was and not w.trust[(e["aid"], e["family"])]
        f = self.rd.facts(e); k = f["kind"]; st.hear(f)
        if k == "leaving":
            for p in co.person_of.get(f["person"], []): w.leaving[p] = f["month"]
            w.head = {d: w.boss(d) for d in co.depts}
        elif k == "clearance":
            for p in co.person_of.get(f["person"], []): co.people[p] = {**co.people[p], "clearance": 0}
        elif k == "reserved":
            s = w.ev.steps.get((f["pid"], f["step"]))
            if s: s.reserved = True
        elif k == "surge": q = co.requests[f["rid"]]; co.requests[f["rid"]] = {**q, "n": next((n for n in f["nums"] if n != q["n"]), q["n"])}
        elif k == "approver" and f["style"]: st.kind[f["dept"]] = {f["style"]: 1.0}
        elif k == "system":
            for s in w.ev.steps.values():
                if s.sysid == f["old"]: s.sysid = f["new"]
        elif k == "fold":
            a, b = f["old"], f["new"]; sw = lambda r: b if r == a else r
            for s in w.ev.steps.values(): s.owner, s.approver = sw(s.owner), sw(s.approver)
            w.ev.policy = {x: sw(r) for x, r in w.ev.policy.items()}; w.head = {d: sw(r) for d, r in w.head.items()}; g = co.roles[b]["grade"]
            for i, p in co.people.items():
                if p["role"] == a: co.people[i] = {**p, "role": b, "grade": g}
        return k in ("leaving", "clearance", "reserved", "surge", "approver", "system", "fold", "merger")


def run(w, st, base):
    """Month by month: {month: {job: {key: row}}}, the stop calls, and which records are of a kind that matters."""
    ch = Changes(w, st); before = snapshot(w, st); state = copy.deepcopy(base); out, stops, matter = {}, {}, {}
    for m in range(1, 7):
        for i, e in enumerate(w.co.events.get(m, []), 1): matter[f"m{m}#{i}"] = ch.apply(e)
        now = snapshot(w, st); up = out[m] = {j: {} for j in "3456"}; stops[m] = []
        for j in "3456":
            for k in {**before[j], **now[j]}:
                a, b = before[j].get(k), now[j].get(k)
                if a == b: continue
                row = {"agent": "NONE", "reads": [], "capsule": []} if b is None and j == "5" else b if b is None or k not in state[j] or a is None else {**state[j][k], **{f: v for f, v in b.items() if a.get(f) != v}}
                if row is not None: up[j][k] = state[j][k] = row
                if j == "5" and a and not w.trust.get((a["agent"], w.ev.steps[k].family), True) and (k, a["agent"]) not in ch.moved: ch.moved[(k, a["agent"])] = m; stops[m].append((k, now["4"].get(k, before["4"][k])["escalation"]))
        before = now
    return out, stops, matter
