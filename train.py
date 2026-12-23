"""Fit everything on the 14 training companies: python train.py --kit <kit>/round-2 --out model.json"""
import argparse, json, os
from collections import Counter
from rework.company import rd
from rework.fit_texts import rows_for
from rework.reader import Texts
from rework.work import FLAGS


def fit(kit, paths, vocab=None, keep=None):
    """keep(pattern) decides, once per sentence pattern, whether training may see it (used by stress.py)."""
    vocab = vocab or rd(f"{kit}/baselines/train_vocab.json"); texts = {}; seen = {}
    for p in paths:
        for k, v in rows_for(p, vocab).items(): texts.setdefault(k, []).extend((t, y) for t, y in v if y and (keep is None or seen.setdefault(t, keep(t))))
    prefs = [rd(f"{p}/truth/prefs.json") for p in paths]; sponsor = {}
    for p, x in zip(paths, prefs):
        w = rd(f"{p}/truth/job2.json")["weights"]; sponsor.update({x["sponsor"][d]: w[d] for d in w})
    prior = {k: Counter(x[k] for x in prefs).most_common() for k in FLAGS}
    return {"vocab": vocab, "texts": {k: Texts.fit(v) for k, v in texts.items() if v}, "prior": prior, "sponsor": sponsor}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--kit", required=True); ap.add_argument("--out", default="model.json"); a = ap.parse_args()
    d = f"{a.kit}/data/train"; m = fit(a.kit, [f"{d}/{c}" for c in sorted(os.listdir(d))]); json.dump(m, open(a.out, "w"), indent=0, sort_keys=True); print({k: v["n"] for k, v in m["texts"].items()})
