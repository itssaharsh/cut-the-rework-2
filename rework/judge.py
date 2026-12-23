"""Predict the approver: compare each draft with our own answer and name the correction."""
from .plan import can_pilot


def verdicts(w, st, P, most, matter):
    ev, co = w.ev, w.co; out = []
    for d in co.drafts:
        j, k, f, v = d["job"], d["key"], d["field"], d["value"]; mine = v; reason = None
        if j == 1: r = ev.rows.get(k); mine = (r is not None) if f == "real" else r["owner"] if r else v
        elif j == 2: a, b = [w.step_of.get(x) for x in k]; mine = k[0] if a and b and w.heat(a) >= w.heat(b) else k[1] if a and b else v
        elif j in (3, 4, 5):
            s = w.step_of.get(k)
            if s: r = {3: w.j3, 4: w.j4, 5: w.j5}[j].get(s.key) or w.slot(s, w.P, w.j4[s.key]); mine = r.get(f, v)
        elif j == 6:
            q = co.requests[k]; bad = [g for g in (st.gate(co.people[p], q) if co.people[p]["dept"] in q["pool"] else "skill" for p in v) if g]
            if bad: mine, reason = None, bad[0]
            elif not any(p >= .05 and st.pick(q, kind)["performers"] == sorted(v) for kind, p in st.kind[q["dept"]].items()): mine, reason = None, "better_fit"
        elif j == 7: mine = can_pilot(P, k) if f == "can_be_pilot" and k in P else v if f == "can_be_pilot" or v <= most else most
        elif j == 8: mine = matter.get(k, False)
        same = sorted(mine) == sorted(v) if isinstance(mine, list) and isinstance(v, list) else mine == v
        out.append({"did": d["did"], "verdict": "approve" if same else "send_back", "corrected": None if same else reason or mine})
    return out
