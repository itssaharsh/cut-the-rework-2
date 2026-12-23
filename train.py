"""What the entry learns from the 14 training companies before it sees a new one: python train.py --kit <kit>/round-2
Only counts and tables: the kit's word list, how common each unwritten preference is, and the four sponsor weight profiles. The sentence model is used as published."""

import argparse
import json
import os
from collections import Counter

from rework.company import rd
from rework.work import FLAGS


def fit(kit, paths, vocab=None):
    prefs = [rd(f"{p}/truth/prefs.json") for p in paths]
    sponsor = {}
    for p, x in zip(paths, prefs):
        weights = rd(f"{p}/truth/job2.json")["weights"]
        sponsor.update({x["sponsor"][d]: weights[d] for d in weights})
    prior = {k: Counter(x[k] for x in prefs).most_common() for k in FLAGS}
    return {"vocab": vocab or rd(f"{kit}/baselines/train_vocab.json"), "prior": prior, "sponsor": sponsor}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", required=True)
    ap.add_argument("--out", default="model.json")
    a = ap.parse_args()
    folder = f"{a.kit}/data/train"
    with open(a.out, "w") as f:
        json.dump(fit(a.kit, [f"{folder}/{c}" for c in sorted(os.listdir(folder))]), f, indent=0, sort_keys=True)
