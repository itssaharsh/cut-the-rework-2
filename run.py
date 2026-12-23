"""python run.py --data <folder of companies> --out <folder> [--arm full|on|off|card_off] [--model model.json]"""
import argparse, json, os, time
from rework.company import Company, wr
from rework.evidence import Evidence
from rework.work import Work
from rework.staff import People
from rework import change, judge, plan


def solve(path, out, model, arm="full", curve=None):
    co = Company(path, arm, curve); ev = Evidence(co, model); w = Work(ev, model); w.solve(); jobs = co.jobs; live = {k: s for k, s in ev.steps.items() if co.procs[s.pid]["kind"] == "live"}
    if 1 in jobs: wr(f"{out}/job1.jsonl", [r for r in ev.rows.values() if co.procs[r["process"]]["kind"] != "history"])
    if 2 in jobs:
        wr(f"{out}/job2.jsonl", [{"src": x, "score": round(w.heat(s), 5)} for s in live.values() for x in s.src])
        wr(f"{out}/job2_meta.json", {"weights": w.W, "automatable": {p: v for p, v in w.automatable().items() if co.procs[p]["kind"] == "live"}})
    if 3 in jobs:
        ent = {r["src"]: r["entity"] for r in co.checks}; ent.update({n["nid"]: n["entity"] for n in co.notes})
        wr(f"{out}/job3.jsonl", [{"src": x, **w.j3[k], "exception": ent[x] in s.exception} for k, s in live.items() for x in s.src])
    if 4 in jobs: wr(f"{out}/job4.jsonl", [{"src": s.src[0], **w.j4[k]} for k, s in live.items() if w.j3[k]["keep"]])
    if 5 in jobs: wr(f"{out}/job5.jsonl", [{"src": s.src[0], **w.j5[k]} for k, s in live.items() if w.j3[k]["keep"] and k in w.j5])
    st = People(ev); st.learn(); given6 = {r["rid"]: r for r in co.given[6]}
    j6 = [given6.get(rid) or st.fill(q, st.kind[q["dept"]]) for rid, q in co.requests.items() if q["kind"] == "live"]
    if 6 in jobs: wr(f"{out}/job6.jsonl", j6)
    yes = [r["regulated_processes_started_in_one_month"] for r in co.sponsor if r.get("verdict") == "approve" and "regulated_processes_started_in_one_month" in r]; most = max(yes) if yes else 2
    P, j7 = plan.job7(w, j6, co.c["capacity_per_month"], most)
    if 7 in jobs: wr(f"{out}/job7.json", j7)
    drafts = judge.verdicts(w, st, P, most, {})
    base = {"3": {k: w.j3[k] for k in live}, "4": {k: w.j4[k] for k in live if w.j3[k]["keep"]}, "5": {k: w.j5[k] for k in live if w.j3[k]["keep"] and k in w.j5}, "6": {r["rid"]: {k: v for k, v in r.items() if k != "rid"} for r in j6}}
    ups, stops, matter = change.run(w, st, base)
    if 8 in jobs:
        for m in ups:
            for j, rows in ups[m].items(): wr(f"{out}/job8/m{m}/job{j}.jsonl", [{"rid": k, **r} if j == "6" else {"src": ev.steps[k].src[0], **r, **({"exception": False} if j == "3" else {})} for k, r in rows.items()])
            wr(f"{out}/job8/m{m}/stop.jsonl", [{"src": ev.steps[k].src[0], "to": to} for k, to in stops[m]])
    by8 = {d["did"]: d for d in co.drafts if d["job"] == 8}
    for r in drafts:
        if r["did"] in by8: v = by8[r["did"]]["value"]; mine = matter.get(by8[r["did"]]["key"], False); r.update(verdict="approve" if mine == v else "send_back", corrected=None if mine == v else mine)
    wr(f"{out}/planted.jsonl", drafts)
    return co, ev, w, st, P


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--out", required=True); ap.add_argument("--arm", default="full"); ap.add_argument("--curve", type=int); ap.add_argument("--model", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json"))
    a = ap.parse_args(); m = json.load(open(a.model)); t = time.time()
    for c in sorted(x for x in os.listdir(a.data) if os.path.isdir(f"{a.data}/{x}")): solve(f"{a.data}/{c}", f"{a.out}/{c}", m, a.arm, a.curve)
    print(f"{time.time() - t:.1f} s")
