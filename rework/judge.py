"""Predict the approver: compare each draft with our own answer and name the correction."""

from .plan import can_pilot


def verdicts(w, st, P, most):
    """One verdict per draft. Drafts about the monthly records (Job 8) are settled later by records()."""
    out = []
    for d in w.co.drafts:
        mine, reason = own_answer(w, st, P, most, d)
        out.append(verdict(d, mine, reason))
    return out


def verdict(d, mine, reason=None):
    v = d["value"]
    same = sorted(mine) == sorted(v) if isinstance(mine, list) and isinstance(v, list) else mine == v
    return {
        "did": d["did"],
        "verdict": "approve" if same else "send_back",
        "corrected": None if same else reason or mine,
    }


def own_answer(w, st, P, most, d):
    """(our answer to the question the draft answers, the reason a wrong team is sent back)."""
    job, key, field, value = d["job"], d["key"], d["field"], d["value"]
    if job == 1:
        row = w.ev.rows.get(key)
        return (row is not None if field == "real" else row["owner"] if row else value), None
    if job == 2:
        a, b = [w.step_of.get(x) for x in key]
        return (key[0] if w.heat(a) >= w.heat(b) else key[1]) if a and b else value, None
    if job in (3, 4, 5) and key in w.step_of:
        s = w.step_of[key]
        row = {3: w.j3, 4: w.j4, 5: w.j5}[job].get(s.key) or w.slot(s, w.P, w.j4[s.key])
        return row.get(field, value), None
    if job == 6:
        reason = wrong_team(w.co, st, w.co.requests[key], value)
        return (None, reason) if reason else (value, None)
    if job == 7 and field == "can_be_pilot":
        return can_pilot(P, key) if key in P else value, None
    if job == 7:
        return min(value, most), None
    return value, None


def wrong_team(co, st, q, team):
    """The first gate somebody fails, "better_fit" when no likely approver would choose this team, or None."""
    for p in team:
        gate = st.gate(co.people[p], q) if co.people[p]["dept"] in q["pool"] else "skill"
        if gate:
            return gate
    likely = [k for k, chance in st.kind[q["dept"]].items() if chance >= 0.05]
    return None if any(st.pick(q, k)["performers"] == sorted(team) for k in likely) else "better_fit"


def records(drafts, out, matter):
    """Fill in the drafts that ask whether one monthly record changes what is correct."""
    for i, d in enumerate(drafts):
        if d["job"] == 8:
            out[i] = verdict(d, matter.get(d["key"], False))
