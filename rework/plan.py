"""Job 7. The plan inputs, a scheduler that respects every limit, and a small search over the order of starts."""

import math
import random
from collections import Counter

GAIN = {"automate": 1.0, "augment": 0.3, "humanize": 0.0}


def inputs(w, staffing):
    """Value, effort, dependencies, regulated, earliest month and volume of every live process."""
    ev, co = w.ev, w.co
    late = Counter(
        co.requests[r["rid"]]["dept"] for r in staffing if r["escalate"] and co.requests[r["rid"]]["kind"] == "live"
    )
    P = {}
    for pid, p in co.procs.items():
        if p["kind"] != "live":
            continue
        S = [s for s in ev.steps.values() if s.pid == pid and w.j3[s.key]["keep"]]
        vol = lambda s: s.level or 300
        P[pid] = {
            "value": sum(vol(s) * s.mins / 60 * GAIN[w.j3[s.key]["mode"]] for s in S),
            "effort": max(1, math.ceil(len(S) / 4)),
            "deps": [],
            "regulated": sum(s.reserved for s in S) >= 0.2 * max(1, len(S)),
            "name": p["name"],
            "earliest": 1 + min(2, math.ceil(late[p["dept"]] / 2)),
            "volume": sum(map(vol, S)),
        }
    for _, f in ev.facts:
        if f["kind"] == "depends" and f["a"] in P and f["b"] in P:
            a, b = (f["a"], f["b"]) if f["first"] == "p1" else (f["b"], f["a"])
            P[b]["deps"].append(a)
    return P


def can_pilot(P, pid):
    e = sorted(x["effort"] for x in P.values())
    n = len(e)
    med = (e[(n - 1) // 2] + e[n // 2]) / 2
    x = P[pid]
    return not x["deps"] and not x["regulated"] and x["effort"] <= med


def schedule(P, order, cap, most):
    """Start each process in the first month that all limits allow, taking them in this order."""
    begun, done, waves, gain = {}, {}, {}, 0.0
    for m in range(1, 13):
        left, regs = cap, 0
        for p in order:
            x = P[p]
            if (
                p in begun
                or m < x["earliest"]
                or (x["effort"] > left and left < cap)
                or (x["regulated"] and regs >= most)
                or any(done.get(d, 99) >= m for d in x["deps"])
            ):
                continue
            begun[p] = m
            done[p] = m + (x["effort"] > 3)
            left -= min(left, x["effort"])
            regs += x["regulated"]
            waves.setdefault(m, []).append(p)
            gain += x["value"] * (12 - done[p])
    return gain, waves, done


def plan(P, cap, most, rounds=1500, seed=7):
    """Highest value per effort first, counting what a process unlocks; then improve by moving one process at a time."""
    after = {p: [q for q in P if p in P[q]["deps"]] for p in P}

    def worth(p, seen=()):
        return P[p]["value"] + sum(0.8 * worth(q, seen + (p,)) for q in after[p] if q not in seen)

    order = sorted(P, key=lambda p: (-worth(p) / P[p]["effort"], P[p]["name"]))
    rng = random.Random(seed)
    if not order:
        return {}, {}, {}

    def mark(o):
        g, waves, done = schedule(P, o, cap, most)
        first = waves.get(min(waves), []) if waves else []
        return g + 1e7 * any(can_pilot(P, p) for p in first), waves, done

    best = mark(order)
    for _ in range(rounds):
        o = order[:]
        p = o.pop(rng.randrange(len(o)))
        o.insert(rng.randrange(len(o) + 1), p)
        new = mark(o)
        if new[0] >= best[0]:
            order, best = o, new
    return best


def appetite(sponsor):
    """The most regulated starts in one month that the sponsor has approved so far; two when nothing is known."""
    field = "regulated_processes_started_in_one_month"
    return max((r[field] for r in sponsor if r.get("verdict") == "approve" and field in r), default=2)


def job7(w, staffing, cap, most):
    P = inputs(w, staffing)
    _, waves, done = plan(P, cap, most)
    if not waves:
        return P, {"pilot": None, "waves": {}, "forecast": {"ratio": 0, "rework": 0, "adoption": 1}}
    first = waves[min(waves)]
    pilot = next((p for p in first if can_pilot(P, p)), first[0])
    live = [p for p in done if done[p] < 12]
    C = w.co.c
    # the rework rate covers every process, not only those in the plan
    total = sum(s.level or 300 for s in w.ev.steps.values())
    fc = {
        "ratio": round((C["support_staff"] - sum(P[p]["value"] for p in live) / 140) / C["front_line"], 4),
        "rework": round(C["current_rework_rate"] * (1 - 0.6 * sum(P[p]["volume"] for p in live) / max(1, total)), 4),
        "adoption": 1.0,
    }
    return P, {"pilot": pilot, "waves": {str(m): v for m, v in waves.items()}, "forecast": fc}
