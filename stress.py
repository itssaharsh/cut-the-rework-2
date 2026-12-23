"""Held-out test: whole companies, words and phrasings kept out of training, harder than dev.
python stress.py --kit <kit>/round-2 [--words .67] [--phrases .5] [--seeds 3]
Trains on companies T01 to T07, scores on T08 to T14 and dev. Each seed hides a different share of the action and object words and of the sentence patterns."""
import argparse, json, multiprocessing, os, random, statistics, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from rework.reader import gerunds
from rename import rename
import phrases, train


def hide(vocab, share, rng):
    """Drop whole words: a phrase and its -ing form go together."""
    v = json.loads(json.dumps(vocab)); ing = {g for a in v["act"] for g in gerunds(a)}
    for a in sorted(x for x in v["act"] if x not in ing):
        if rng.random() < share: [v["act"].pop(x, None) for x in {a} | gerunds(a)]
    for o in sorted(v["obj"]):
        if rng.random() < share: v["obj"].pop(o)
    return v


def one(job):
    kit, new, sentences, seed, src, name = job; sys.path.insert(0, kit); from ctr2 import score; import run
    m = json.load(open(src)); out = f"{os.path.dirname(src)}/{seed}/{name}"; data = f"{kit}/data/{name}"
    if new: data = f"{out}/data"; rename(f"{kit}/data/{name}", data, json.load(open(f"{os.path.dirname(src)}/labels.json")), seed, sentences=getattr(phrases, sentences) if sentences else None)
    run.solve(data, out, m); r = score.score_company(data, out)
    return seed, r["scores"], r["detail"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--kit", required=True); ap.add_argument("--words", type=float, default=.67); ap.add_argument("--phrases", type=float, default=.5); ap.add_argument("--seeds", type=int, default=3); ap.add_argument("--detail", default=""); ap.add_argument("--new", action="store_true", help="also rewrite each test company in made-up words, new name layouts and opaque field names")
    ap.add_argument("--sentences", choices=["WORK", "SEALED"], help="with --new: say every fact in new sentences from phrases.py")
    a = ap.parse_args(); kit = os.path.abspath(os.path.expanduser(a.kit)); tr = [f"T{i:02d}" for i in range(1, 8)]; te = [f"train/T{i:02d}" for i in range(8, 15)] + [f"dev/D{i:02d}" for i in range(1, 5)]; W = {**{str(j): 9 for j in range(1, 8)}, "8": 17, "planted": 10}
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []; full = json.load(open(f"{kit}/baselines/train_vocab.json")); json.dump(train.fit(kit, [f"{kit}/data/train/T{i:02d}" for i in range(1, 15)]), open(f"{tmp}/labels.json", "w"))
        for s in range(a.seeds):
            rng = random.Random(s); v = hide(full, a.words, rng); m = train.fit(kit, [f"{kit}/data/train/{t}" for t in tr], full, lambda p: rng.random() >= a.phrases); m["vocab"] = v
            json.dump(m, open(f"{tmp}/{s}.json", "w")); jobs += [(kit, a.new, a.sentences, s, f"{tmp}/{s}.json", c) for c in te]
        with ProcessPoolExecutor(mp_context=multiprocessing.get_context("spawn")) as ex: res = list(ex.map(one, jobs))
    tot = []
    for s in range(a.seeds):
        sc = {j: statistics.mean(r[1][j] for r in res if r[0] == s) for j in W}; tot.append(sum(W[j] * sc[j] / 100 for j in W)); print(f"seed {s}", round(tot[-1], 2), {j: round(x, 1) for j, x in sc.items()})
    print(f"words hidden {a.words}, phrasings hidden {a.phrases}{', all words and layouts new' if a.new else ''}{', new sentences ' + a.sentences if a.sentences else ''}: mean {statistics.mean(tot):.2f} of 90")
    for j in filter(None, a.detail.split(",")):
        ks = {k for r in res for k, v in r[2][j].items() if isinstance(v, (int, float))}; print(j, {k: round(statistics.mean(r[2][j][k] for r in res if isinstance(r[2][j].get(k), (int, float))), 3) for k in sorted(ks)})
