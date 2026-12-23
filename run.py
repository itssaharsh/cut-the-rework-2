"""python run.py --data <folder of companies> --out <folder> [--arm full|on|off|card_off] [--model model.json]"""
import argparse, json, os, time
from rework.company import Company, wr
from rework.evidence import Evidence
from rework.work import Work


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
    return co, ev, w


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--data", required=True); ap.add_argument("--out", required=True); ap.add_argument("--arm", default="full"); ap.add_argument("--curve", type=int); ap.add_argument("--model", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json"))
    a = ap.parse_args(); m = json.load(open(a.model)); t = time.time()
    for c in sorted(x for x in os.listdir(a.data) if os.path.isdir(f"{a.data}/{x}")): solve(f"{a.data}/{c}", f"{a.out}/{c}", m, a.arm, a.curve)
    print(f"{time.time() - t:.1f} s")
