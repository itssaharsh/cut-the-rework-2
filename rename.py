"""Rewrite one training or dev company into words and name layouts nobody trained on: the harder half of the held-out test.
Every action and object phrase gets a made-up replacement, checklist names and log labels get new layouts, and log fields get opaque names. Facts, ids and answers stay as they are."""
import json, os, random, re, shutil
from rework.company import Company
from rework.reader import Lexicon, gerunds

LINES = ["{A} an {o}", "{O} - {a}", "{A} every {o}", "{O} / {a}", "{A} {o} (where needed)", "{O} ({a})", "{O} to {a}", "Usual: {a} {o}"]
LABELS = ["{O} - {a}", "{A} {o}", "{O}, {a}", "{a} > {o}", "{A} this {o}", "{O} for {a}"]


def word(rng, n): return "".join(rng.choice("bdfgklmnprstvz") + rng.choice("aeiou") for _ in range(n)) + rng.choice("dklmnrt")


def rename(src, dst, vocab, seed=0, formats=True, words=1.0):
    rng = random.Random(f"{seed}{os.path.basename(src)}"); co = Company(src); lex = Lexicon(co, vocab); new = {}; ing = {g for a in lex.acts for g in gerunds(a)}
    for a in sorted(x for x in lex.acts if x not in ing):
        if rng.random() >= words: continue
        b = word(rng, 2) + ("" if rng.random() < .7 else " " + rng.choice(["up", "off", "over", "for", "with"])); new[a] = b
        for g in gerunds(a): new[g] = sorted(gerunds(b))[0]
    for o in sorted(lex.objs):
        if rng.random() < words: new[o] = rng.choice(["{} {}", "{}", "{} of {}", "{} {}"]).format(word(rng, 2), word(rng, 3)) if rng.random() < .8 else word(rng, 3)
    rx = re.compile(r"(?<![A-Za-z])(" + "|".join(map(re.escape, sorted(new, key=len, reverse=True))) + r")(?![A-Za-z])", re.I); keep = re.compile("|".join(map(re.escape, sorted({p["name"] for p in co.procs.values()} | {x["title"] for x in co.c["roles"]} | {s["name"] for s in co.c["systems"]} | {d["name"] for d in co.c["depts"]}, key=len, reverse=True))))
    def one(m): b = new[m[0].lower()]; return b[0].upper() + b[1:] if m[0][0].isupper() else b
    def text(t):
        out, i = [], 0
        for m in keep.finditer(t): out += [rx.sub(one, t[i:m.start()]), m[0]]; i = m.end()
        return "".join(out) + rx.sub(one, t[i:])
    def name(n, forms):
        a, o = lex.names[n]; a, o = new.get(a, a), new.get(o, o)
        if not formats: return text(n)
        return rng.choice(forms).format(a=a, o=o, A=a[0].upper() + a[1:], O=o[0].upper() + o[1:])
    shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst); label = {}
    def each(path, fn):
        rows = [json.loads(x) for x in open(path) if x.strip()]
        with open(path, "w") as f: f.writelines(json.dumps(fn(r)) + "\n" for r in rows)
    each(f"{dst}/checklists.jsonl", lambda r: {**r, "name": name(r["name"], LINES), "instruction": text(r["instruction"])})
    for p in ["notes.jsonl", "rules.jsonl"] + [f"events/{x}" for x in os.listdir(f"{dst}/events")]: each(f"{dst}/{p}", lambda r: {**r, "text": text(r["text"])} if "text" in r else r)
    cols = {}
    def log(r): return {cols.setdefault(k, f"f{len(cols)}_{word(rng, 1)}"): label.setdefault(v, name(v, LABELS)) if v in lex.names else v for k, v in r.items()}
    for x in os.listdir(f"{dst}/logs"): each(f"{dst}/logs/{x}", log)
