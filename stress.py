"""Held-out tests, harder than the practice set.

python stress.py --kit <kit>/round-2 [--words .67] [--new] [--sentences WORK|SEALED] [--seeds 3]
    Learns from companies T01 to T07, scores on T08 to T14 and the practice companies. Each seed hides a different share of the known words.
python stress.py --kit <kit>/round-2 --industries [--words 0]
    Seven rounds. Each keeps one industry out of training, with every word only that industry uses, and scores on its companies.
python stress.py --kit <kit>/round-2 --dates
    The practice companies as they are, only a third of the dates written as "9 Mar 2027", which no training or practice company does."""

import argparse
import json
import multiprocessing
import os
import random
import shutil
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import phrases
import train
from rename import redate, rename
from rework.reader import gerunds

POINTS = {**{str(j): 9 for j in range(1, 8)}, "8": 17, "planted": 10}


def hide(vocab, gone):
    """Drop whole words: a phrase and its -ing form go together."""
    v = json.loads(json.dumps(vocab))
    ing = {g for a in v["act"] for g in gerunds(a)}
    for a in sorted(x for x in v["act"] if x not in ing):
        if gone({a} | gerunds(a)):
            for x in {a} | gerunds(a):
                v["act"].pop(x, None)
    for o in sorted(v["obj"]):
        if gone({o}):
            v["obj"].pop(o)
    return v


def text_of(company):
    out = []
    for folder, _, names in os.walk(company):
        if not folder.endswith("truth"):
            for n in names:
                with open(f"{folder}/{n}") as f:
                    out.append(f.read().lower())
    return "\n".join(out)


def one(job):
    kit, new, sentences, plain, dates, tag, src, name = job
    sys.path.insert(0, kit)
    from ctr2 import score

    import run

    with open(src) as f:
        model = json.load(f)
    out, data = f"{os.path.dirname(src)}/{tag}/{name}", f"{kit}/data/{name}"
    said = Counter()
    if dates:
        data = shutil.copytree(data, f"{out}/data")
        redate(data, name)
    if new:
        data = f"{out}/data"
        full = {**model, "vocab": json.load(open(f"{kit}/baselines/train_vocab.json"))}
        words = getattr(phrases, sentences) if sentences else None
        said = rename(f"{kit}/data/{name}", data, full, tag, sentences=words)
    if plain:
        from baselines import plain_code

        plain_code.run(data, out)
    else:
        run.solve(data, out, model)
    result = score.score_company(data, out)
    return tag, result["scores"], result["detail"], said


def plan(a, kit, tmp):
    """The companies to score, each with the file of what was learned without it."""
    full = json.load(open(f"{kit}/baselines/train_vocab.json"))
    names = [f"train/T{i:02d}" for i in range(1, 15)] + [f"dev/D{i:02d}" for i in range(1, 5)]
    jobs = []
    if a.dates:
        model = shutil.copy(f"{os.path.dirname(os.path.abspath(__file__))}/model.json", f"{tmp}/dates.json")
        return [(kit, False, None, a.plain, True, "dates", model, n) for n in names[14:]]
    if a.industries:
        groups = defaultdict(list)
        for n in names:
            groups[json.load(open(f"{kit}/data/{n}/company.json"))["industry"]].append(n)
        folds = [(x, [n for n in names[:14] if n not in groups[x]], groups[x]) for x in sorted(groups)]
    else:
        folds = [(s, names[:7], names[7:]) for s in range(a.seeds)]
    for tag, known, test in folds:
        rng = random.Random(str(tag) if a.industries else tag)
        seen = "\n".join(text_of(f"{kit}/data/{n}") for n in known) if a.industries else None
        vocab = hide(
            full, lambda words: (seen is not None and not any(w in seen for w in words)) or rng.random() < a.words
        )
        print(tag, "words known:", len(vocab["act"]) + len(vocab["obj"]), "of", len(full["act"]) + len(full["obj"]))
        with open(f"{tmp}/{tag}.json", "w") as f:
            json.dump(train.fit(kit, [f"{kit}/data/{n}" for n in known], vocab), f)
        jobs += [(kit, a.new, a.sentences, a.plain, False, tag, f"{tmp}/{tag}.json", n) for n in test]
    return jobs


def total(rows):
    scores = {j: statistics.mean(r[1][j] for r in rows) for j in POINTS}
    return sum(POINTS[j] * scores[j] / 100 for j in POINTS), {j: round(x, 1) for j, x in scores.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", required=True)
    ap.add_argument("--words", type=float, default=0.67, help="share of the known words to hide")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--detail", default="", help="jobs to break down, such as 3,4")
    ap.add_argument(
        "--new",
        action="store_true",
        help="rewrite each test company in made-up words, new name layouts and opaque field names",
    )
    ap.add_argument(
        "--sentences", choices=["WORK", "SEALED"], help="with --new: say every fact in new sentences from phrases.py"
    )
    ap.add_argument("--industries", action="store_true", help="keep one industry at a time out of training")
    ap.add_argument("--dates", action="store_true", help="practice companies with a third of the dates in a new form")
    ap.add_argument("--plain", action="store_true", help="score the kit's plain code on the same companies instead")
    a = ap.parse_args()
    sealed = a.sentences == "SEALED"  # only the total is shown for these sentences
    if sealed and a.detail:
        ap.error("no --detail with SEALED")
    with tempfile.TemporaryDirectory() as tmp:
        jobs = plan(a, os.path.abspath(os.path.expanduser(a.kit)), tmp)
        with ProcessPoolExecutor(mp_context=multiprocessing.get_context("spawn")) as pool:
            res = list(pool.map(one, jobs))
    groups = defaultdict(list)
    for r in res:
        groups[r[0]].append(r)
    for tag, rows in groups.items():
        print(tag, len(rows), "companies", round(total(rows)[0], 2), "" if sealed else total(rows)[1])
    mean = total(res)[0] if a.industries else statistics.mean(total(rows)[0] for rows in groups.values())
    print(
        f"words hidden {0 if a.dates else a.words}, new words and layouts {a.new}, new sentences {a.sentences}, industries held out {a.industries}, new dates {a.dates or a.new}: mean {mean:.2f} of 90"
    )
    said = sum((r[3] for r in res), Counter())
    if said:
        kept = Counter({k.removeprefix("kept "): n for k, n in said.items() if k.startswith("kept ")})
        print(f"sentences: {said.total() - kept.total()} said in a new way, {kept.total()} kept: {dict(kept)}")
    for j in filter(None, a.detail.split(",")):
        keys = sorted({k for r in res for k, v in r[2][j].items() if isinstance(v, (int, float))})
        print(
            j,
            {
                k: round(statistics.mean(r[2][j][k] for r in res if isinstance(r[2][j].get(k), (int, float))), 3)
                for k in keys
            },
        )
