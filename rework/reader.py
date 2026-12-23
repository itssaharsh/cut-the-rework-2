"""Turn text into typed facts. Structure first (what kinds of thing a sentence names), the trained reader only where structure leaves a choice."""
import json, math, re
from collections import Counter, defaultdict

SPLIT = re.compile(r"^(.*) (?:the|each) (.*?)$")
tok = lambda t: re.findall(r"[a-z<>_]+", t.lower())


def gerunds(v):
    """collect -> collecting, dispatch -> dispatching, square -> squaring, tie out -> tying out, map -> mapping"""
    w, _, rest = v.partition(" "); rest = f" {rest}" if rest else ""
    out = {w + "ing"}
    if w.endswith("ie"): out.add(w[:-2] + "ying")
    elif w.endswith("e"): out.add(w[:-1] + "ing")
    if re.search(r"[^aeiou][aeiou][bdgklmnprt]$", w): out.add(w + w[-1] + "ing")
    return {g + rest for g in out}


class Groups:
    """Union-find over phrases, weighted: weak links are dropped before joining."""
    def __init__(self): self.w = Counter(); self.seen = Counter()
    def add(self, a, b): self.seen[a] += 1; self.seen[b] += 1; self.w[tuple(sorted((a, b)))] += 1
    def join(self, known, floor=2, share=.04):
        up = {x: x for x in self.seen}
        def find(x):
            while up[x] != x: up[x] = up[up[x]]; x = up[x]
            return x
        cls = {x: known.get(x) for x in self.seen}
        for (a, b), n in sorted(self.w.items(), key=lambda kv: (-kv[1], kv[0])):
            if n < floor or n < share * min(self.seen[a], self.seen[b]): continue
            ra, rb = find(a), find(b)
            if ra == rb or (cls[ra] and cls[rb] and cls[ra] != cls[rb]): continue
            up[rb] = ra; cls[ra] = cls[ra] or cls[rb]
        return {x: cls[find(x)] or "new:" + find(x) for x in self.seen}


class Lexicon:
    """Every action and object phrase this company uses, each mapped to one meaning."""
    def __init__(self, co, vocab):
        self.vocab = vocab; acts, objs = Counter(), Counter(); self.names = {}
        def split(name):
            n = " ".join(name.lower().split())
            if ": " in n: o, a = n.split(": ", 1); return a, o
            m = SPLIT.match(n)
            return (m[1], m[2]) if m else None
        plain = []; sure = {split(r["name"])[1] for r in co.checks if ": " in r["name"]} | set(vocab["obj"])  # after a colon the object stands alone
        for r in co.checks:
            s = split(r["name"])
            if s and s[1] in sure: self.names[r["name"]] = s; acts[s[0]] += 1; objs[s[1]] += 1
            else: plain.append(r["name"])
        self.acts, self.objs = set(acts) | set(vocab["act"]), set(objs) | set(vocab["obj"])
        labels = {x["label"] for x in co.logs}
        for n in plain + sorted(labels):
            s = self.cut(n.lower())
            if s: self.names[n] = s; self.acts.add(s[0]); self.objs.add(s[1])
        self.orx = re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, sorted(self.objs, key=len, reverse=True))) + r")(?![a-z])")
        # objects: a step's instruction names the same thing as the step, often in another word
        G = Groups()
        for r in co.checks:
            s = self.names.get(r["name"]); m = self.orx.findall(r["instruction"].lower())
            if s and m: G.add(s[1], max(m, key=len))
            elif s: G.add(s[1], s[1])
        for n in labels:
            if n in self.names: G.add(self.names[n][1], self.names[n][1])
        self.obj = {**vocab["obj"], **G.join(vocab["obj"])}
        # actions: a log row and a checklist line for one entity, process and object describe the same action
        A, rows, lines = Groups(), defaultdict(set), defaultdict(set)
        for x in co.logs:
            if x["label"] in self.names: a, o = self.names[x["label"]]; rows[(x["entity"], x["pid"], self.obj.get(o))].add(a)
        for r in co.checks:
            if r["name"] in self.names: a, o = self.names[r["name"]]; lines[(r["entity"], r["pid"], self.obj.get(o))].add(a); A.add(a, a)
        for k, al in lines.items():
            if len(al) == 1:
                for b in rows.get(k, ()):
                    if len(rows[k]) <= 2: A.add(next(iter(al)), b)
        for v in rows.values():
            for a in v: A.add(a, a)
        self.act = {**vocab["act"], **A.join(vocab["act"])}
        for a, c in list(self.act.items()):
            for g in gerunds(a): self.act.setdefault(g, c)
        self.arx = re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, sorted(self.act, key=len, reverse=True))) + r")(?![a-z])")
        self.memo = {}

    def cut(self, n):
        """Split 'gather client file' where the left part is a known action phrase or the right part a known object phrase."""
        w = n.split(); best = None
        for i in range(1, len(w)):
            a, o = " ".join(w[:i]), " ".join(w[i:]); s = (a in self.acts) + (o in self.objs)
            if s and (best is None or s > best[0]): best = (s, a, o)
        return best and best[1:]

    def step(self, name):
        s = self.names.get(name)
        return (self.act.get(s[0]), self.obj.get(s[1])) if s else (None, None)

    def find(self, text):
        """The action and object a sentence names: the closest pair with the action first."""
        if text in self.memo: return self.memo[text]
        t = text.lower(); os_ = [(m.start(), m[1]) for m in self.orx.finditer(t)]; as_ = [(m.start(), m.end(), m[1]) for m in self.arx.finditer(t)]; best = None
        for i, o in os_:
            for s, e, a in as_:
                if s < i and (e <= i): d = i - e
                else: continue
                k = (d, 0 if a.partition(" ")[0].endswith("ing") else 1)
                if best is None or k < best[0]: best = (k, a, o)
        r = (self.act.get(best[1]), self.obj.get(best[2])) if best and best[0][0] <= 12 else (None, self.obj.get(os_[-1][1]) if os_ else None)
        self.memo[text] = r; return r


class Texts:
    """The choice structure cannot make. Bag-of-words classifier over masked sentences, fitted on the training companies."""
    def __init__(self, params): self.p = params
    @staticmethod
    def words(t):
        w = tok(t); return set(w) | {f"{a} {b}" for a, b in zip(w, w[1:])}
    @classmethod
    def fit(cls, rows):
        n, c = Counter(y for _, y in rows), defaultdict(Counter)
        for t, y in rows:
            for w in cls.words(t): c[w][y] += 1
        return {"n": n, "c": c}
    def __call__(self, task, text):
        p = self.p[task]; ys = sorted(p["n"]); N = sum(p["n"].values()); s = {}
        for y in ys:
            s[y] = math.log(p["n"][y] / N)
            for w in self.words(text):
                if w in p["c"]: s[y] += math.log((p["c"][w].get(y, 0) + .5) / (p["n"][y] + 1))
        return max(ys, key=lambda y: s[y])


NUM = re.compile(r"\d+(?:\.\d+)?")
CITE = re.compile(r"\b(?:[A-Z][A-Za-z]+ )+\d+\.\d+")


class Reader:
    def __init__(self, co, model):
        self.co, self.lex, self.ask = co, Lexicon(co, model["vocab"]), Texts(model["texts"])
        self.fam = {w: f for f, w in model["vocab"]["fam_word"].items()}; self.famrx = re.compile("|".join(sorted(self.fam, key=len, reverse=True)))
        self.dn = {d["name"]: d["id"] for d in co.c["depts"]}; seen = defaultdict(set)
        for n in co.notes:  # a sentence that names nothing and turns up in several kinds of note is small talk
            for s in self.sentences(n["text"]): seen[NUM.sub("#", s)].add((n["kind"], bool(n["author"]), bool(co.rx["proc"].search(n["text"]))))
        self.chat = {s for s, k in seen.items() if len(k) >= 3}

    @staticmethod
    def sentences(t): return re.split(r"(?<=[.?!]) (?=[A-Z<])", t)

    def strip(self, t):
        keep = [s for s in self.sentences(t) if NUM.sub("#", s) not in self.chat]
        return " ".join(keep) or t

    def mask(self, text):
        c = self.co; t = c.rx["proc"].sub("<proc>", text); t = c.rx["person"].sub("<person>", t); t = c.rx["role"].sub("<role>", t); t = c.rx["sys"].sub("<sys>", t)
        t = CITE.sub("<cite>", t); t = re.sub(r"\bRQ\d+\b", "<rq>", t); t = re.sub(r"\bE\d+\b", "<ent>", t)
        for d in sorted(self.dn, key=len, reverse=True): t = re.sub(rf"\b{re.escape(d)}\b", "<dept>", t)
        low = t.lower(); m = [(x.start(), x.end()) for x in self.lex.orx.finditer(low)]
        if m: s, e = m[-1]; t = t[:s] + "<obj>" + t[e:]
        for x in reversed(list(self.lex.arx.finditer(t.lower()))):
            if x[1].partition(" ")[0].endswith("ing"): t = t[:x.start()] + "<act>" + t[x.end():]; break
        return NUM.sub("#", t)

    def facts(self, n):
        """One note, rule or event as a dict: kind plus the slots it fills."""
        c, t = self.co, self.strip(n["text"]); P = [c.pid_of[x] for x in c.rx["proc"].findall(t)]; bare = c.rx["proc"].sub(" ", t); R = [c.titles[x.lower()] for x in c.rx["role"].findall(bare)]
        N = c.rx["person"].findall(t); E = re.findall(r"\bE\d+\b", t); Q = re.findall(r"\bRQ\d+\b", t); num = [int(x) for x in re.findall(r"\d+", re.sub(r"\b(?:RQ|E|S|RL)\d+\b|\d+\.\d+", " ", bare))]
        D = [self.dn[d] for d in sorted(self.dn, key=len, reverse=True) if re.search(rf"\b{re.escape(d)}\b", c.rx["role"].sub(" ", bare))][:1]
        F = [self.fam[x] for x in self.famrx.findall(bare.lower())]; step = self.lex.find(bare) if P else (None, None); k, src = n.get("kind"), n.get("source") or n.get("type")
        f = {"pid": P[0] if P else None, "step": step, "role": R[0] if R else None, "person": N[0] if N else None, "text": t}
        if src == "sla": return {**f, "kind": "sla", "obj": self.lex.find(bare)[1], "hours": num[0] if num else 24}
        if src == "policy": return {**f, "kind": "policy", "dept": D[0] if D else c.roles[R[0]]["dept"] if R else None, "family": F[0] if F else None}
        if src in ("regulation",): return {**f, "kind": self.ask("rule", self.mask(t))}
        if src == "hr" or k == "hr":
            m = [x for x in num if x <= 24]
            return {**f, "kind": "leaving", "month": m[-1]} if N and m and src != "hr" else {**f, "kind": self.ask("hr", self.mask(t)), "month": m[-1] if m else None}
        if Q and N: return {**f, "kind": "waiver", "rid": Q[0]}
        if Q: return {**f, "kind": "surge", "rid": Q[0], "nums": num}
        if k == "memo" and len(set(P)) == 2: return {**f, "kind": "depends", "a": P[0], "b": next(p for p in P if p != P[0]), "first": self.ask("depends", self.order(t))}
        if k == "memo" and E and P: return {**f, "kind": "exception" if re.search(r"\d+\.\d+", t) else "habit", "entity": E[0]}
        if k == "memo" and len(set(R)) == 2: return {**f, "kind": "fold", "old": R[0], "new": next(r for r in R if r != R[0])}
        if k == "memo" and re.search(r"\bS\d+\b", t) and c.rx["sys"].search(t): return {**f, "kind": "system", "old": next(s["id"] for s in c.c["systems"] if s["name"] == c.rx["sys"].search(t)[0]), "new": re.search(r"\bS\d+\b", t)[0]}
        if k == "memo" and E: return {**f, "kind": "merger", "entity": E[0]}
        if k == "memo" and D: return {**f, "kind": "approver", "dept": D[0], "style": self.ask("approver", self.mask(t))}
        if n.get("author") and len(num) >= 2: return {**f, "kind": "capacity", "person": n["author"], "hours": num[1]}
        if n.get("author") and F: return {**f, "kind": "refusal", "person": n["author"], "family": F[0]}
        if P and R and k == "checkin": return {**f, "kind": "unwritten"}
        if P and k == "complaint": return {**f, "kind": "complaint"}
        if P and k == "checkin": return {**f, "kind": "stuck"}
        return {**f, "kind": "nothing"}

    def order(self, text):
        """Dependency memos: mark first- and second-named process so the direction can be read."""
        seen = {}
        return self.co.rx["proc"].sub(lambda m: "<p1>" if seen.setdefault(m[0], len(seen)) == 0 else "<p2>", text)
