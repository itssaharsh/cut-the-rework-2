"""Rewrite one training or dev company into words and name layouts nobody trained on: the harder half of the held-out test.
Every action and object phrase gets a made-up replacement, checklist names and log labels get new layouts, log fields get opaque names, and a third of the dates are written as "9 Mar 2027".
Facts, ids and answers stay as they are."""

import json
import os
import random
import re
import shutil
from collections import Counter

from rework.company import Company, pdate
from rework.evidence import Evidence
from rework.reader import CITE, gerunds

LINES = [
    "{A} an {o}",
    "{O} - {a}",
    "{A} every {o}",
    "{O} / {a}",
    "{A} {o} (where needed)",
    "{O} ({a})",
    "{O} to {a}",
    "Usual: {a} {o}",
]
LABELS = ["{O} - {a}", "{A} {o}", "{O}, {a}", "{a} > {o}", "{A} this {o}", "{O} for {a}"]


def word(rng, n):
    return "".join(rng.choice("bdfgklmnprstvz") + rng.choice("aeiou") for _ in range(n)) + rng.choice("dklmnrt")


def each(path, fn):
    """Rewrite every row of a file."""
    rows = [json.loads(x) for x in open(path) if x.strip()]
    with open(path, "w") as f:
        f.writelines(json.dumps(fn(r)) + "\n" for r in rows)


def redate(company, seed):
    """Write a third of the dates in a form no training or practice company has: 9 Mar 2027."""
    rng = random.Random(f"dates{seed}")

    def one(s):
        if rng.random() >= 1 / 3:
            return s
        d = pdate(s, company)
        return f"{d.day} {d:%b %Y}"

    certified = lambda p: {**p, "certificates": {k: one(v) for k, v in p["certificates"].items()}}
    each(f"{company}/people.jsonl", certified)
    each(f"{company}/requests.jsonl", lambda q: {**q, "start": one(q["start"])})
    for x in sorted(os.listdir(f"{company}/events")):
        each(f"{company}/events/{x}", lambda e: certified(e) if e["type"] == "person" else e)


def slots(ev, r, f):
    """What one sentence says: its kind and the pieces to say it again. None when it is left as it is."""
    co, rd, t = ev.co, ev.rd, f["text"]
    k = f["kind"]
    bare = co.rx["proc"].sub(" ", t)
    act, obj = rd.lex.pair(bare)
    g = lambda rx, d="": (re.search(rx, t) or [0, d])[1]
    procs, role = co.rx["proc"].findall(t), co.rx["role"].findall(bare)
    fam = rd.famrx.search(co.rx["role"].sub(" ", bare).lower())
    cite = CITE.search(t)
    s = {
        "proc": procs[0] if procs else "",
        "act": act,
        "obj": obj,
        "role": role[0] if role else "",
        "person": f["person"],
        "ent": g(r"\b(E\d+)\b"),
        "cite": re.sub("^Under ", "", cite[0]) if cite else "",
        "rq": f.get("rid"),
        "fam": fam[0] if fam else "",
        "month": f.get("month"),
        "hours": f.get("hours"),
        "dept": next((d for d in sorted(rd.dn, key=len, reverse=True) if d in co.rx["role"].sub(" ", bare)), ""),
    }
    if k == "stuck" and (f["pid"], f["step"]) not in ev.steps:
        k = "rumour"
    if k == "capacity":
        s.update(zip(("rec", "true"), re.findall(r"\d+", t)))
    if k == "depends":
        a, b = procs[0], next(p for p in procs if p != procs[0])
        s.update(first=a if f["first"] == "p1" else b, second=b if f["first"] == "p1" else a)
    if k == "fold":
        s.update(old=role[0], new=role[1])
    if k == "system":
        s.update(sys=co.rx["sys"].search(t)[0], name=g(r"runs on (.+?) \("), new=f["new"])
    if k == "merger":
        s["name"] = t.split()[0]
    if k == "surge":
        s.update(now=f["nums"][0], was=f["nums"][1])
    if k == "approver":
        k = f["style"]
    return k, s


def item(ev, r):
    t = r["text"]
    role, fam = ev.co.rx["role"].search(t), ev.rd.famrx.search(t.lower())
    why = re.search(r"(?:work when|output where|work in which|if) (.+)\.$", t)
    form = re.search(r"three bullet points|a short table|a checklist|a one-paragraph summary", t)
    dom = re.match(r"How to read the (.+?) data", t)
    if ev.co.rx["person"].search(t):
        return None
    if dom:
        return "howto", {"dom": dom[1]}
    if role and form:
        return "shows", {"role": role[0], "form": form[0]}
    if role and fam and why:
        return "returns", {"role": role[0], "fam": fam[0], "why": why[1]}


def rename(src, dst, model, seed=0, formats=True, words=1.0, sentences=None):
    """model: a reader fitted on the company's own wording, used only to know what each sentence says before it is said again."""
    rng = random.Random(f"{seed}{os.path.basename(src)}")
    co = Company(src)
    ev = Evidence(co, model)
    lex = ev.rd.lex
    new = {}
    said = Counter()
    ing = {g for a in lex.acts for g in gerunds(a)}
    for a in sorted(x for x in lex.acts if x not in ing):
        if rng.random() >= words:
            continue
        b = word(rng, 2) + ("" if rng.random() < 0.7 else " " + rng.choice(["up", "off", "over", "for", "with"]))
        new[a] = b
        for g in gerunds(a):
            new[g] = sorted(gerunds(b))[0]
    for o in sorted(lex.objs):
        if rng.random() < words:
            new[o] = (
                rng.choice(["{} {}", "{}", "{} of {}", "{} {}"]).format(word(rng, 2), word(rng, 3))
                if rng.random() < 0.8
                else word(rng, 3)
            )
    rx = re.compile(
        r"(?<![A-Za-z])(" + "|".join(map(re.escape, sorted(new, key=len, reverse=True))) + r")(?![A-Za-z])", re.I
    )
    keep = re.compile(
        "|".join(
            map(
                re.escape,
                sorted(
                    {p["name"] for p in co.procs.values()}
                    | {x["title"] for x in co.c["roles"]}
                    | {s["name"] for s in co.c["systems"]}
                    | {d["name"] for d in co.c["depts"]}
                    | {f(w) for w in ev.rd.fam for f in (str, str.capitalize)},
                    key=len,
                    reverse=True,
                ),
            )
        )
    )

    def one(m):
        b = new[m[0].lower()]
        return b[0].upper() + b[1:] if m[0][0].isupper() else b

    def text(t):
        out, i = [], 0
        for m in keep.finditer(t):
            out += [rx.sub(one, t[i : m.start()]), m[0]]
            i = m.end()
        return "".join(out) + rx.sub(one, t[i:])

    def name(n, forms):
        a, o = lex.names[n]
        a, o = new.get(a, a), new.get(o, o)
        if not formats:
            return text(n)
        return rng.choice(forms).format(a=a, o=o, A=a[0].upper() + a[1:], O=o[0].upper() + o[1:])

    def again(t, core, k, s):
        """Say the core sentence in a new way, with the made-up words filled in; small talk around it stays."""
        if not sentences or k not in sentences or core not in t:
            said[f"kept {k}"] += 1
            return text(t)
        i = t.index(core)
        s = {a: text(str(b)) if a in ("act", "obj") and b else b for a, b in s.items()}
        x = rng.choice(sentences[k]).format(**s)
        said[k] += 1
        return text(t[:i]) + x[0].upper() + x[1:] + text(t[i + len(core) :])

    def note(r):
        if "text" not in r:
            return r
        f = ev.rd.facts(r)
        return {**r, "text": again(r["text"], f["text"], *slots(ev, r, f))}

    def rule(r):
        return {
            **r,
            "instruction": again(
                r["instruction"], r["instruction"], ev.kind(r["instruction"]), {"obj": lex.pair(r["instruction"])[1]}
            ),
        }

    def shelf(r):
        x = item(ev, r) if sentences else None
        if not x:
            said["kept context item"] += 1
            return r
        return {**r, "text": again(r["text"], r["text"], *x)}

    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)
    label = {}
    redate(dst, f"{seed}{os.path.basename(src)}")
    each(f"{dst}/checklists.jsonl", lambda r: {**rule(r), "name": name(r["name"], LINES)})
    for p in ["notes.jsonl", "rules.jsonl"] + [f"events/{x}" for x in os.listdir(f"{dst}/events")]:
        each(f"{dst}/{p}", note)
    for p in ("context_items.jsonl", "context/human/presentation_items.jsonl"):
        each(f"{dst}/{p}", shelf)
    cols = {"entity": "entity", "process": "process"}  # every layout in the kit keeps these two names

    def log(r):
        return {
            cols.setdefault(k, f"f{len(cols)}_{word(rng, 1)}"): label.setdefault(v, name(v, LABELS))
            if v in lex.names
            else v
            for k, v in r.items()
        }

    for x in os.listdir(f"{dst}/logs"):
        each(f"{dst}/logs/{x}", log)
    return said
