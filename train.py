"""Fit everything on the 14 training companies: python train.py --kit <kit>/round-2 --out model.json"""
import argparse, json, os
from collections import Counter, defaultdict
from rework.company import rd
from rework.fit_texts import rows_for
from rework.encoder import ASK, ENCODER, fit as fit_head, untrained
from rework.work import FLAGS


def heads(texts):
    """One trained head per open reading. Each different sentence counts once, with the answer it had most often."""
    out = {}
    for task, rows in texts.items():
        votes = defaultdict(Counter)
        for text, answer in rows: votes[text][answer] += 1
        votes = {t: c for t, c in votes.items() if sum(c.values()) >= (20 if task == "instruction" else 1)}; ENCODER.read(task, votes)
        out[task] = fit_head(task, [(ENCODER.seen[(task, t)], c.most_common(1)[0][0]) for t, c in sorted(votes.items())])
    return {task: out.get(task) or untrained(task) for task in ASK}


def fit(kit, paths, vocab=None, keep=None):
    """keep(pattern) decides, once per sentence pattern, whether training may see it (used by stress.py)."""
    vocab = vocab or rd(f"{kit}/baselines/train_vocab.json"); texts = {}; seen = {}
    for p in paths:
        for k, v in rows_for(p, vocab).items(): texts.setdefault(k, []).extend((t, y) for t, y in v if y and (keep is None or seen.setdefault(t, keep(t))))
    prefs = [rd(f"{p}/truth/prefs.json") for p in paths]; sponsor = {}
    for p, x in zip(paths, prefs):
        w = rd(f"{p}/truth/job2.json")["weights"]; sponsor.update({x["sponsor"][d]: w[d] for d in w})
    prior = {k: Counter(x[k] for x in prefs).most_common() for k in FLAGS}
    return {"vocab": vocab, "heads": heads(texts), "prior": prior, "sponsor": sponsor}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--kit", required=True); ap.add_argument("--out", default="model.json"); a = ap.parse_args()
    d = f"{a.kit}/data/train"; m = fit(a.kit, [f"{d}/{c}" for c in sorted(os.listdir(d))]); json.dump(m, open(a.out, "w"), indent=0, sort_keys=True); print({k: [[round(x, 2) for x in r] for r in v] for k, v in m["heads"].items()})
