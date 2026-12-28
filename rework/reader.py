"""Turn text into typed facts. Structure first (what kinds of thing a sentence names), the sentence model only where structure leaves a choice."""

import math
import re
from collections import Counter, defaultdict

import numpy as np

from .encoder import Choices
from .link import Groups, align

PUNCT = re.compile(r"\s*[:;,/|<>()\[\]=–—]+\s*|\s+-+\s+")
DET = {"the", "each", "every", "a", "an", "any", "this", "that", "all"}
tok = lambda t: re.findall(r"[a-z<>_]+", t.lower())


def gerunds(v):
    """collect -> collecting, dispatch -> dispatching, square -> squaring, tie out -> tying out, map -> mapping"""
    w, _, rest = v.partition(" ")
    rest = f" {rest}" if rest else ""
    out = {w + "ing"}
    if w.endswith("ie"):
        out.add(w[:-2] + "ying")
    elif w.endswith("e"):
        out.add(w[:-1] + "ing")
    if re.search(r"[^aeiou][aeiou][bdgklmnprt]$", w):
        out.add(w + w[-1] + "ing")
    return {g + rest for g in out}


class Lexicon:
    """Every action and object phrase this company uses, each mapped to one meaning. Known words come from training; the rest is learned from the company itself."""

    def __init__(self, co, vocab):
        self.vocab = vocab
        self.names = self.split_all({r["name"] for r in co.checks} | {x["label"] for x in co.logs}, vocab)
        self.acts, self.objs = (
            {a for a, _ in self.names.values()} | set(vocab["act"]),
            {o for _, o in self.names.values()} | set(vocab["obj"]),
        )
        self.orx = re.compile(
            r"(?<![a-z])(" + "|".join(map(re.escape, sorted(self.objs, key=len, reverse=True))) + r")(?![a-z])"
        )
        name = {r["src"]: self.names[r["name"]] for r in co.checks}
        self.link(co, name)
        self.arx = re.compile(
            r"(?<![a-z])(" + "|".join(map(re.escape, sorted(self.act, key=len, reverse=True))) + r")(?![a-z])"
        )
        self.memo = {}
        self.learn(co, name)

    def link(self, co, name):
        """Which words mean the same: from groups the approver made, from instructions, and from lists that describe the same work."""
        vocab = self.vocab
        same = defaultdict(set)  # lines the approver has put in one group are one step under several names
        for r in co.approved[1] + co.given[1]:
            if r["src"] in name:
                same[(r["process"], r["group"])].add(name[r["src"]])
        G, A = Groups(), Groups()
        for v in same.values():
            v = sorted(v)
            for (a, o), (b, q) in zip(v, v[1:]):
                G.add(o, q, 3)
                A.add(a, b, 3)
        # a step's instruction names the same thing as the step, often in another word
        for r in co.checks:
            s = name[r["src"]]
            m = self.orx.findall(r["instruction"].lower())
            G.add(s[1], max(m, key=len) if m else s[1])
        lines, rows, by = defaultdict(list), defaultdict(dict), defaultdict(dict)
        for r in co.checks:
            x = (*name[r["src"]], r["stated_owner"], r["order"])
            lines[(r["entity"], r["pid"])].append(x)
        for x in co.logs:
            rows[(x["entity"], x["pid"])].setdefault(x["label"], (*self.names[x["label"]], x["perf"]))
        for (e, p), v in lines.items():
            by[p][e] = v
        for l, r, w in align([(v, list(rows[k].values())) for k, v in lines.items() if k in rows], places=False) + align(
            [(v[a], v[b]) for v in by.values() for a, b in zip(sorted(v), sorted(v)[1:])], places=True
        ):
            if w > 0.5:
                A.add(l[0], r[0], w)
                G.add(l[1], r[1], w)
        self.obj = {**vocab["obj"], **G.join(vocab["obj"])}
        self.act = {**vocab["act"], **A.join(vocab["act"])}
        for a, c in list(self.act.items()):
            for g in gerunds(a):
                self.act.setdefault(g, c)

    @staticmethod
    def splits(name, joins=()):
        """Every way to read a name as (action, object, what is left over). Words run action first, as in any instruction; around punctuation or a joining phrase either side may be the action."""
        out = []
        seg = [x for x in (s.strip() for s in PUNCT.split(name.lower())) if x]
        bare = lambda w: " ".join(w[w[0] in DET :][: len(w) - (w[-1] in DET) or None]) if w else ""
        for k, s in enumerate(seg):
            w = s.split()
            rest = tuple(seg[:k] + seg[k + 1 :])
            for i in range(1, len(w)):
                if w[i] in DET:
                    continue
                l = bare(w[:i])
                if l:
                    out.append((l, " ".join(w[i:]), rest))
                for n in (1, 2):
                    j = " ".join(w[i : i + n])
                    r = bare(w[i + n :])
                    if j in joins and l and r:
                        out += [(l, r, rest + (j,)), (r, l, rest + (j,))]
        clean = [bare(s.split()) or s for s in seg]
        for i in range(len(seg)):
            for j in range(i + 1, len(seg)):
                rest = tuple(x for k, x in enumerate(seg) if k not in (i, j))
                out += [(clean[j], clean[i], rest), (clean[i], clean[j], rest)]
        return out or [(clean[0] if clean else name, clean[0] if clean else name, ())]

    def split_all(self, names, vocab):
        """Pick the reading whose two halves recur most across the company and whose leftover is a stock phrase, not lost meaning; the counts settle in a few rounds."""
        N = len(names) or 1
        seen, mid = Counter(), Counter()
        for n in names:
            seg = [x for x in (s.strip() for s in PUNCT.split(n.lower())) if x]
            seen.update(set(seg))
            for s in seg:
                w = s.split()
                mid.update(
                    {
                        " ".join(w[i : i + k])
                        for k in (1, 2)
                        for i in range(1, len(w) - k)
                        if not set(w[i : i + k]) <= DET
                    }
                )
        joins = {j for j, c in mid.items() if c >= 0.02 * N}
        S = [
            (n, a, o, math.prod((seen[r] or mid[r]) / N for r in rest))
            for n in names
            for a, o, rest in self.splits(n, joins)
        ]
        if not S:
            return {}
        code = lambda words: np.unique(words, return_inverse=True)
        (_, name), (acts, act), (objs, obj) = (code([s[k] for s in S]) for k in range(3))
        q = np.array([s[3] for s in S])
        known_act, known_obj = 3.0 * np.isin(acts, list(vocab["act"])), 3.0 * np.isin(objs, list(vocab["obj"]))
        w = q
        for _ in range(9):
            x = w / np.bincount(name, w)[name]
            w = (np.bincount(act, x) + known_act)[act] * (np.bincount(obj, x) + known_obj)[obj] * q
        best = {}
        for (n, a, o, p), x in zip(S, w.tolist()):
            best[n] = max(best.get(n, (-1.0,)), (x, a, o, p))
        return {n: b[1:3] for n, b in best.items()}

    def learn(self, co, name):
        """What each action and object means for the contract, from training or, for a new word, from this company's approved contracts."""
        v = self.vocab
        fam, dom, trig, n = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter), Counter()
        for r in co.approved[4] + co.given[4]:
            if r["src"] in name:
                a, o = name[r["src"]]
                o = self.obj[o]
                fam[self.act.get(a)][r["skill"]] += 1
                n[o] += 1
                for t in r["triggers"]:
                    trig[o][t] += 1
        for r in co.approved[5] + co.given[5]:
            if r["src"] in name and r["reads"]:
                dom[self.obj[name[r["src"]][1]]][r["reads"][0]] += 1
        # a tie goes to the first name in the alphabet, never to the line that comes first in the file
        top = lambda c, k, d: min(c[k], key=lambda x: (-c[k][x], x)) if c.get(k) else d
        self.family = {a: v["family"].get(a) or top(fam, a, "intake") for a in set(self.act.values())}
        self.domain = {o: v["domain"].get(o) or top(dom, o, "operational") for o in set(self.obj.values())}
        often = lambda o, t: n[o] and trig[o][t] > 0.5 * n[o]
        self.amount = {
            o for o in self.domain if (o in v["amount"] if o in v["domain"] else often(o, "amount_over_limit"))
        }
        self.sensitive = {
            o for o in self.domain if (o in v["sensitive"] if o in v["domain"] else often(o, "sensitive_case"))
        }

    def step(self, name):
        s = self.names.get(name)
        return (self.act.get(s[0]), self.obj.get(s[1])) if s else (None, None)

    def find(self, text):
        """The action and object a sentence names, as meanings."""
        if text not in self.memo:
            a, o = self.pair(text)
            self.memo[text] = (self.act.get(a), self.obj.get(o))
        return self.memo[text]

    def pair(self, text):
        """The action and object phrases a sentence names: the closest pair with the action first."""
        t = text.lower()
        os_ = [(m.start(), m[1]) for m in self.orx.finditer(t)]
        as_ = [(m.start(), m.end(), m[1]) for m in self.arx.finditer(t)]
        best = None
        for i, o in os_:
            for s, e, a in as_:
                if s < i and (e <= i):
                    d = i - e
                else:
                    continue
                k = (d, 0 if a.partition(" ")[0].endswith("ing") else 1)
                if best is None or k < best[0]:
                    best = (k, a, o)
        return best[1:] if best and best[0][0] <= 12 else (None, os_[-1][1] if os_ else None)


NUM = re.compile(r"\d+(?:\.\d+)?")
CITE = re.compile(r"\b(?:[A-Z][A-Za-z]+ )+\d+\.\d+")


class Reader:
    def __init__(self, co, model):
        self.co, self.lex, self.ask = co, Lexicon(co, model["vocab"]), Choices()
        self.fam = {w: f for f, w in model["vocab"]["fam_word"].items()}
        self.famrx = re.compile("|".join(sorted(self.fam, key=len, reverse=True)))
        self.dn = {d["name"]: d["id"] for d in co.c["depts"]}
        self.depts = [(re.compile(rf"\b{re.escape(d)}\b"), d) for d in sorted(self.dn, key=len, reverse=True)]
        self.masked = {}
        seen = defaultdict(set)
        for n in co.notes:  # a sentence that names nothing and turns up in several kinds of note is small talk
            for s in self.sentences(n["text"]):
                seen[NUM.sub("#", s)].add((n["kind"], bool(n["author"]), bool(co.rx["proc"].search(n["text"]))))
        self.chat = {s for s, k in seen.items() if len(k) >= 3}

    @staticmethod
    def sentences(t):
        return re.split(r"(?<=[.?!]) (?=[A-Z<])", t)

    def strip(self, t):
        keep = [s for s in self.sentences(t) if NUM.sub("#", s) not in self.chat]
        return " ".join(keep) or t

    def mask(self, text):
        """The sentence with every name in it swapped for the kind of thing it names."""
        if text not in self.masked:
            self.masked[text] = self.hide(text)
        return self.masked[text]

    def hide(self, text):
        c = self.co
        t = c.rx["proc"].sub("<proc>", text)
        t = c.rx["person"].sub("<person>", t)
        t = c.rx["role"].sub("<role>", t)
        t = c.rx["sys"].sub("<sys>", t)
        t = CITE.sub("<cite>", t)
        t = re.sub(r"\bRQ\d+\b", "<rq>", t)
        t = re.sub(r"\bE\d+\b", "<ent>", t)
        for rx, _ in self.depts:
            t = rx.sub("<dept>", t)
        low = t.lower()
        m = [(x.start(), x.end()) for x in self.lex.orx.finditer(low)]
        if m:
            s, e = m[-1]
            t = t[:s] + "<obj>" + t[e:]
        for x in reversed(list(self.lex.arx.finditer(t.lower()))):
            if x[1].partition(" ")[0].endswith("ing"):
                t = t[: x.start()] + "<act>" + t[x.end() :]
                break
        return NUM.sub("#", t)

    def facts(self, n):
        """One note, rule or event as a dict: its kind and the slots it fills. What a sentence names decides the kind; the model is asked only where that leaves a choice."""
        x = self.named(n)
        f = {
            "pid": x["procs"][0] if x["procs"] else None,
            "step": self.lex.find(x["bare"]) if x["procs"] else (None, None),
            "role": x["roles"][0] if x["roles"] else None,
            "person": x["people"][0] if x["people"] else None,
            "text": x["text"],
        }
        kind, source = n.get("kind"), n.get("source") or n.get("type")
        if source in ("sla", "policy", "regulation"):
            more = self.rule(source, x)
        elif source == "hr" or kind == "hr":
            month = [v for v in x["numbers"] if v <= 24]
            leaving = x["people"] and month
            more = (
                {"kind": "leaving", "month": month[-1]}
                if leaving
                else {"kind": "clearance" if x["people"] else "nothing"}
            )
        elif x["requests"]:
            more = {"kind": "waiver" if x["people"] else "surge", "rid": x["requests"][0], "nums": x["numbers"]}
        else:
            more = (kind == "memo" and self.memo(x)) or self.said(n, x)
        return {**f, **more}

    def named(self, n):
        """Everything a sentence names, in the order it is named."""
        c, t = self.co, self.strip(n["text"])
        bare = c.rx["proc"].sub(" ", t)
        no_role = c.rx["role"].sub(" ", bare)
        no_ids = re.sub(r"\b(?:RQ|E|S|RL)\d+\b|\d+\.\d+", " ", bare)
        return {
            "text": t,
            "bare": bare,
            "procs": [c.pid_of[p] for p in c.rx["proc"].findall(t)],
            "roles": [c.titles[r.lower()] for r in c.rx["role"].findall(bare)],
            "people": c.rx["person"].findall(t),
            "entities": re.findall(r"\bE\d+\b", t),
            "requests": re.findall(r"\bRQ\d+\b", t),
            "numbers": [int(v) for v in re.findall(r"\d+", no_ids)],
            "dept": next((self.dn[d] for rx, d in self.depts if rx.search(no_role)), None),
            "family": next((self.fam[v] for v in self.famrx.findall(bare.lower())), None),
        }

    def rule(self, source, x):
        if source == "sla":
            return {"kind": "sla", "obj": self.lex.find(x["bare"])[1], "hours": (x["numbers"] or [24])[0]}
        if source == "policy":
            dept = x["dept"] or (self.co.roles[x["roles"][0]]["dept"] if x["roles"] else None)
            return {"kind": "policy", "dept": dept, "family": x["family"]}
        return {"kind": self.ask("rule", self.mask(x["text"]))}

    def memo(self, x):
        c, t, procs, roles = self.co, x["text"], x["procs"], x["roles"]
        if len(set(procs)) == 2:
            other = next(p for p in procs if p != procs[0])
            return {"kind": "depends", "a": procs[0], "b": other, "first": self.ask("depends", self.order(t))}
        if x["entities"] and procs:
            return {"kind": "exception" if re.search(r"\d+\.\d+", t) else "habit", "entity": x["entities"][0]}
        if len(set(roles)) == 2:
            old, new = sorted(set(roles), key=lambda r: c.roles[r]["grade"])
            return {"kind": "fold", "old": old, "new": new}  # a role folds into the one above it
        system, new = c.rx["sys"].search(t), re.search(r"\bS\d+\b", t)
        if system and new:
            old = next(s["id"] for s in c.c["systems"] if s["name"] == system[0])
            return {"kind": "system", "old": old, "new": new[0]}
        if x["entities"]:
            return {"kind": "merger", "entity": x["entities"][0]}
        if x["dept"]:
            return {"kind": "approver", "dept": x["dept"], "style": self.ask("approver", self.mask(t))}
        return None

    def said(self, n, x):
        """What a person or a team says about their own work."""
        who, numbers, kind = n.get("author"), x["numbers"], n.get("kind")
        if who and len(numbers) >= 2:  # the hours that differ from the record are the true ones
            recorded = self.co.people[who]["free_hours"]
            return {
                "kind": "capacity",
                "person": who,
                "hours": next((v for v in reversed(numbers) if v != recorded), numbers[-1]),
            }
        if who and x["family"]:
            return {"kind": "refusal", "person": who, "family": x["family"]}
        if x["procs"] and kind == "checkin":
            return {"kind": "unwritten" if x["roles"] else "stuck"}
        if x["procs"] and kind == "complaint":
            return {"kind": "complaint"}
        return {"kind": "nothing"}

    def order(self, text):
        """Dependency memos: mark first- and second-named process so the direction can be read."""
        seen = {}
        return self.co.rx["proc"].sub(lambda m: "<p1>" if seen.setdefault(m[0], len(seen)) == 0 else "<p2>", text)
