"""Turn text into typed facts. Structure first (what kinds of thing a sentence names), the trained reader only where structure leaves a choice."""
import json, math, re
from collections import Counter, defaultdict
from .link import Groups, align

PUNCT = re.compile(r"\s*[:;,/|<>()\[\]=–—]+\s*|\s+-+\s+"); DET = {"the", "each", "every", "a", "an", "any", "this", "that", "all"}
tok = lambda t: re.findall(r"[a-z<>_]+", t.lower())


def gerunds(v):
    """collect -> collecting, dispatch -> dispatching, square -> squaring, tie out -> tying out, map -> mapping"""
    w, _, rest = v.partition(" "); rest = f" {rest}" if rest else ""
    out = {w + "ing"}
    if w.endswith("ie"): out.add(w[:-2] + "ying")
    elif w.endswith("e"): out.add(w[:-1] + "ing")
    if re.search(r"[^aeiou][aeiou][bdgklmnprt]$", w): out.add(w + w[-1] + "ing")
    return {g + rest for g in out}


class Lexicon:
    """Every action and object phrase this company uses, each mapped to one meaning. Known words come from training; the rest is learned from the company itself."""
    def __init__(self, co, vocab):
        self.vocab = vocab; self.names = self.split_all({r["name"] for r in co.checks} | {x["label"] for x in co.logs}, vocab)
        self.acts, self.objs = {a for a, _ in self.names.values()} | set(vocab["act"]), {o for _, o in self.names.values()} | set(vocab["obj"])
        self.orx = re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, sorted(self.objs, key=len, reverse=True))) + r")(?![a-z])"); name = {r["src"]: self.names[r["name"]] for r in co.checks}
        same = defaultdict(set)  # lines the approver has put in one group are one step under several names
        for r in co.approved[1] + co.given[1]:
            if r["src"] in name: same[(r["process"], r["group"])].add(name[r["src"]])
        G, A = Groups(), Groups()
        for v in same.values():
            v = sorted(v)
            for (a, o), (b, q) in zip(v, v[1:]): G.add(o, q, 3); A.add(a, b, 3)
        # a step's instruction names the same thing as the step, often in another word
        for r in co.checks:
            s = name[r["src"]]; m = self.orx.findall(r["instruction"].lower()); G.add(s[1], max(m, key=len) if m else s[1])
        lines, rows, by = defaultdict(list), defaultdict(dict), defaultdict(dict)
        for r in co.checks: x = (*name[r["src"]], r["stated_owner"], r["order"]); lines[(r["entity"], r["pid"])].append(x)
        for x in co.logs: rows[(x["entity"], x["pid"])].setdefault(x["label"], (*self.names[x["label"]], x["perf"]))
        for (e, p), v in lines.items(): by[p][e] = v
        owner = lambda l, r: 3.0 if l[2] == r[2] else 1.0; near = lambda l, r: (2.0 if l[2] == r[2] else 1.0) / (1 + abs(l[3] - r[3]))
        for l, r, w in align([(v, list(rows[k].values()), owner) for k, v in lines.items() if k in rows]) + align([(v[a], v[b], near) for v in by.values() for a, b in zip(sorted(v), sorted(v)[1:])]):
            if w > .5: A.add(l[0], r[0], w); G.add(l[1], r[1], w)
        self.obj = {**vocab["obj"], **G.join(vocab["obj"])}; self.act = {**vocab["act"], **A.join(vocab["act"])}
        for a, c in list(self.act.items()):
            for g in gerunds(a): self.act.setdefault(g, c)
        self.arx = re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, sorted(self.act, key=len, reverse=True))) + r")(?![a-z])")
        self.memo = {}; self.learn(co, name)

    @staticmethod
    def splits(name, joins=()):
        """Every way to read a name as (action, object, what is left over). Words run action first, as in any instruction; around punctuation or a joining phrase either side may be the action."""
        out = []; seg = [x for x in (s.strip() for s in PUNCT.split(name.lower())) if x]; bare = lambda w: " ".join(w[w[0] in DET:][:len(w) - (w[-1] in DET) or None]) if w else ""
        for k, s in enumerate(seg):
            w = s.split(); rest = tuple(seg[:k] + seg[k + 1:])
            for i in range(1, len(w)):
                if w[i] in DET: continue
                l = bare(w[:i])
                if l: out.append((l, " ".join(w[i:]), rest))
                for n in (1, 2):
                    j = " ".join(w[i:i + n]); r = bare(w[i + n:])
                    if j in joins and l and r: out += [(l, r, rest + (j,)), (r, l, rest + (j,))]
        clean = [bare(s.split()) or s for s in seg]
        for i in range(len(seg)):
            for j in range(i + 1, len(seg)): rest = tuple(x for k, x in enumerate(seg) if k not in (i, j)); out += [(clean[j], clean[i], rest), (clean[i], clean[j], rest)]
        return out or [(clean[0] if clean else name, clean[0] if clean else name, ())]

    def split_all(self, names, vocab):
        """Pick the reading whose two halves recur most across the company and whose leftover is a stock phrase, not lost meaning; the counts settle in a few rounds."""
        N = len(names) or 1; seen, mid = Counter(), Counter()
        for n in names:
            seg = [x for x in (s.strip() for s in PUNCT.split(n.lower())) if x]; seen.update(set(seg))
            for s in seg: w = s.split(); mid.update({" ".join(w[i:i + k]) for k in (1, 2) for i in range(1, len(w) - k) if not set(w[i:i + k]) <= DET})
        joins = {j for j, c in mid.items() if c >= .02 * N}; S, pa, po = {}, Counter(), Counter()
        for n in names:
            S[n] = [(a, o, math.prod((seen[r] or mid[r]) / N for r in rest)) for a, o, rest in self.splits(n, joins)]; t = sum(x[2] for x in S[n])
            for a, o, q in S[n]: pa[a] += q / t; po[o] += q / t
        for a in vocab["act"]: pa[a] += 3
        for o in vocab["obj"]: po[o] += 3
        for _ in range(8):
            na, no = Counter(), Counter()
            for s in S.values():
                w = [pa[a] * po[o] * q for a, o, q in s]; t = sum(w)
                for (a, o, _), x in zip(s, w): na[a] += x / t; no[o] += x / t
            for a in vocab["act"]: na[a] += 3
            for o in vocab["obj"]: no[o] += 3
            pa, po = na, no
        return {n: max(s, key=lambda x: (pa[x[0]] * po[x[1]] * x[2], x))[:2] for n, s in S.items()}

    def learn(self, co, name):
        """What each action and object means for the contract, from training or, for a new word, from this company's approved contracts."""
        v = self.vocab; fam, dom, trig, n = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter), Counter()
        for r in co.approved[4] + co.given[4]:
            if r["src"] in name:
                a, o = name[r["src"]]; o = self.obj[o]; fam[self.act[a]][r["skill"]] += 1; n[o] += 1
                for t in r["triggers"]: trig[o][t] += 1
        for r in co.approved[5] + co.given[5]:
            if r["src"] in name and r["reads"]: dom[self.obj[name[r["src"]][1]]][r["reads"][0]] += 1
        top = lambda c, k, d: c[k].most_common(1)[0][0] if c.get(k) else d
        self.family = {a: v["family"].get(a) or top(fam, a, "intake") for a in set(self.act.values())}; self.domain = {o: v["domain"].get(o) or top(dom, o, "operational") for o in set(self.obj.values())}
        often = lambda o, t: n[o] and trig[o][t] > .5 * n[o]
        self.amount = {o for o in self.domain if (o in v["amount"] if o in v["domain"] else often(o, "amount_over_limit"))}; self.sensitive = {o for o in self.domain if (o in v["sensitive"] if o in v["domain"] else often(o, "sensitive_case"))}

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
    def also(self, task, rows, weight=3):
        """Add this company's own approved sentences to what training taught."""
        p = self.p.get(task); new = self.fit([r for r in rows for _ in range(weight)])
        if not rows: return
        n, c = Counter(p["n"]) if p else Counter(), {w: Counter(x) for w, x in p["c"].items()} if p else {}
        for w, x in new["c"].items(): c.setdefault(w, Counter()).update(x)
        n.update(new["n"]); self.p = {**self.p, task: {"n": n, "c": c}}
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
            return {**f, "kind": "leaving", "month": m[-1]} if N and m else {**f, "kind": "clearance" if N else "nothing"}
        if Q and N: return {**f, "kind": "waiver", "rid": Q[0]}
        if Q: return {**f, "kind": "surge", "rid": Q[0], "nums": num}
        if k == "memo" and len(set(P)) == 2: return {**f, "kind": "depends", "a": P[0], "b": next(p for p in P if p != P[0]), "first": self.ask("depends", self.order(t))}
        if k == "memo" and E and P: return {**f, "kind": "exception" if re.search(r"\d+\.\d+", t) else "habit", "entity": E[0]}
        if k == "memo" and len(set(R)) == 2: return {**f, "kind": "fold", "old": R[0], "new": next(r for r in R if r != R[0])}
        if k == "memo" and re.search(r"\bS\d+\b", t) and c.rx["sys"].search(t): return {**f, "kind": "system", "old": next(s["id"] for s in c.c["systems"] if s["name"] == c.rx["sys"].search(t)[0]), "new": re.search(r"\bS\d+\b", t)[0]}
        if k == "memo" and E: return {**f, "kind": "merger", "entity": E[0]}
        if k == "memo" and D: return {**f, "kind": "approver", "dept": D[0], "style": self.ask("approver", self.mask(t)) if "approver" in self.ask.p else None}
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
