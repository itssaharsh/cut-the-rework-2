"""python run.py --data <folder of companies> --out <folder> [--arm full|on|off|card_off] [--model model.json]"""

import argparse
import json
import os
import sys
import time
import traceback

from rework import change, judge, plan
from rework.company import Company, wr
from rework.encoder import ENCODER
from rework.evidence import Evidence
from rework.staff import People
from rework.work import Work


def solve(path, out, model, arm="full", curve=None):
    """Read one company, answer every job it asks for, and write the files."""
    co = Company(path, arm, curve)
    ev = Evidence(co, model)
    w = Work(ev, model)
    w.solve()
    live = {k: s for k, s in ev.steps.items() if co.procs[s.pid]["kind"] == "live"}
    kept = {k: s for k, s in live.items() if w.j3[k]["keep"]}
    slots = {k: w.j5[k] for k in kept if k in w.j5}
    st = People(ev)
    st.learn()
    given = {r["rid"]: r for r in co.given[6]}
    asked = {q["rid"]: q for q in co.requests.values() if q["kind"] == "live"} if {6, 7, 8} & set(co.jobs) else {}
    teams = [given.get(i) or st.fill(q, st.kind[q["dept"]]) for i, q in asked.items()]
    most = plan.appetite(co.sponsor)
    P = plan.inputs(w, teams)
    roadmap = plan.job7(w, P, co.c["capacity_per_month"], most) if 7 in co.jobs else None
    write_jobs(co, ev, w, live, kept, slots, teams, roadmap, out)
    asks = [{"job": j, "key": s.src[0]} for j, s in w.questions(live.values()) if j in co.jobs]
    wr(f"{out}/questions.jsonl", asks)

    drafts = judge.verdicts(w, st, P, most)  # before the months change the model
    base = {
        "3": {k: w.j3[k] for k in live},
        "4": {k: w.j4[k] for k in kept},
        "5": slots,
        "6": {r["rid"]: {k: v for k, v in r.items() if k != "rid"} for r in teams},
    }
    ups, stops, matter = change.run(w, st, base if 8 in co.jobs else None)
    if 8 in co.jobs:
        write_months(co, ev, ups, stops, out)
    judge.records(co.drafts, drafts, matter)
    wr(f"{out}/planted.jsonl", drafts)


def legal_exceptions(co, ev):
    """{source line: must its entity keep its own way by law}, as handed in or given for Job 3."""
    entity = {r["src"]: r["entity"] for r in co.checks} | {n["nid"]: n["entity"] for n in co.notes}
    given = {r["src"]: r["exception"] for r in co.given[3]}
    return {x: given.get(x, entity[x] in s.exception) for s in ev.steps.values() for x in s.src}


def write_jobs(co, ev, w, live, kept, slots, teams, roadmap, out):
    """Jobs 1 to 7, one file each. Rows are keyed by source line; one line is enough for jobs 4 and 5."""
    sources = [(x, k, s) for k, s in live.items() for x in s.src]
    legal = legal_exceptions(co, ev)
    share = {p: v for p, v in w.automatable().items() if co.procs[p]["kind"] == "live"}
    files = {
        1: {"job1.jsonl": [r for r in ev.rows.values() if co.procs[r["process"]]["kind"] != "history"]},
        2: {
            "job2.jsonl": [{"src": x, "score": round(w.heat(s), 5)} for x, _, s in sources],
            "job2_meta.json": {"weights": w.W, "automatable": share},
        },
        3: {"job3.jsonl": [{"src": x, **w.j3[k], "exception": legal[x]} for x, k, s in sources]},
        4: {"job4.jsonl": [{"src": s.src[0], **w.j4[k]} for k, s in kept.items()]},
        5: {"job5.jsonl": [{"src": kept[k].src[0], **row} for k, row in slots.items()]},
        6: {"job6.jsonl": teams},
        7: {"job7.json": roadmap},
    }
    for job in files:
        if job in co.jobs:
            for name, rows in files[job].items():
                wr(f"{out}/{name}", rows)


def write_months(co, ev, ups, stops, out):
    """Job 8: only the rows that changed in each month, and the stop-the-line calls."""
    legal = legal_exceptions(co, ev)
    for m, jobs in ups.items():
        for j, rows in jobs.items():
            if j == "6":
                lines = [{"rid": k, **r} for k, r in rows.items()]
            else:
                lines = [{"src": ev.steps[k].src[0], **r} for k, r in rows.items()]
                if j == "3":
                    lines = [{**r, "exception": legal[r["src"]]} for r in lines]
            wr(f"{out}/job8/m{m}/job{j}.jsonl", lines)
        wr(f"{out}/job8/m{m}/stop.jsonl", [{"src": ev.steps[k].src[0], "to": to} for k, to in stops[m]])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--arm", default="full")
    ap.add_argument("--curve", type=int)
    ap.add_argument("--model", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json"))
    a = ap.parse_args()
    with open(a.model) as f:
        m = json.load(f)
    begun, failed = time.time(), []
    for c in sorted(x for x in os.listdir(a.data) if os.path.isdir(f"{a.data}/{x}")):
        start, tokens = time.time(), ENCODER.tokens
        try:
            solve(f"{a.data}/{c}", f"{a.out}/{c}", m, a.arm, a.curve)
        except Exception:  # one company that fails must not cost the ones after it
            traceback.print_exc()
            failed.append(c)
            continue
        print(f"{c}: {time.time() - start:.1f} s, {ENCODER.tokens - tokens} tokens read")
    print(f"{time.time() - begun:.1f} s in all, of it {ENCODER.seconds:.1f} s in the model")
    if ENCODER.missing:
        print("WARNING: the model could not be loaded. These answers were made without it.")
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")
