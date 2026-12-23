"""Find which phrases mean the same by lining up lists that describe the same work: a checklist with its logs, one entity's checklist with the next one's.
A small expectation-maximisation loop: pairs of phrases that keep turning up in matching places gain weight, and better weights give better matches."""

import heapq
from collections import Counter, defaultdict


def settle(M):
    """Each line takes about one partner on the other side: scale columns and rows to one, twice."""
    for _ in range(2):
        for j in range(len(M[0])):
            t = sum(row[j] for row in M) or 1
            for row in M:
                row[j] /= t
        for row in M:
            t = sum(row) or 1
            for j in range(len(row)):
                row[j] /= t


def align(bags, rounds=7, same=3.0):
    """bags: [(left, right, bonus)], items are (action, object, ...). Returns [(left item, right item, confidence)] for the matches it ends with."""
    ca, co, na, no, ma, mo = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    N = 0
    for L, R, _ in bags:
        for r in R:
            N += 1
            ma[r[0]] += 1
            mo[r[1]] += 1
            for l in L:
                w = 1 / len(L)
                ca[l[0], r[0]] += w
                co[l[1], r[1]] += w
                na[l[0]] += w
                no[l[1]] += w
    best = []
    for k in range(rounds):
        xa, xo, ya, yo = Counter(), Counter(), Counter(), Counter()
        best = []
        memo_a, memo_o = {}, {}

        def ra(a, b):
            if (a, b) not in memo_a:
                memo_a[a, b] = (ca[a, b] + same * (a == b) + 0.02) / (na[a] * ma[b] / N + 0.3)
            return memo_a[a, b]

        def ro(a, b):
            if (a, b) not in memo_o:
                memo_o[a, b] = (co[a, b] + same * (a == b) + 0.02) / (no[a] * mo[b] / N + 0.3)
            return memo_o[a, b]

        for L, R, bonus in bags:
            if not L or not R:
                continue
            M = [[ra(l[0], r[0]) * ro(l[1], r[1]) * bonus(l, r) for l in L] for r in R]
            settle(M)
            for r, row in zip(R, M):
                for l, w in zip(L, row):
                    if w > 0.02:
                        xa[l[0], r[0]] += w
                        xo[l[1], r[1]] += w
                        ya[l[0]] += w
                        yo[l[1]] += w
                if k == rounds - 1:
                    j = max(range(len(L)), key=row.__getitem__)
                    best.append((L[j], r, row[j]))
        ca, co, na, no = xa, xo, ya, yo
    return best


class Groups:
    """Join phrases into meanings, strongest evidence first. Two groups join only when their links are more than chance errors, and never across two known meanings."""

    def __init__(self):
        self.w = Counter()
        self.seen = Counter()

    def add(self, a, b, w=1.0):
        self.seen[a] += w
        self.seen[b] += w
        self.w[tuple(sorted((a, b)))] += w

    def join(self, known, share=0.12, floor=1.5):
        home = {x: x for x in self.seen}
        group = {x: {x} for x in self.seen}
        cls = {x: known.get(x) for x in self.seen}
        mass = dict(self.seen)
        link = defaultdict(Counter)
        for (a, b), w in self.w.items():
            if a != b:
                link[a][b] += w
                link[b][a] += w
                strength = lambda a, b: link[a][b] / min(mass[a], mass[b])
        heap = [(-strength(a, b), a, b) for a in link for b in link[a] if a < b]
        heapq.heapify(heap)
        while heap:
            s, a, b = heapq.heappop(heap)
            if a not in group or b not in group or not link[a][b] or abs(-s - strength(a, b)) > 1e-9:
                continue
            if -s < share:
                break
            if link[a][b] < floor or (cls[a] and cls[b] and cls[a] != cls[b]):
                continue
            for x in group.pop(b):
                home[x] = a
                group[a].add(x)
            cls[a] = cls[a] or cls[b]
            mass[a] += mass[b]
            for c, w in link.pop(b).items():
                link[c].pop(b, None)
                if c != a:
                    link[a][c] += w
                    link[c][a] += w
            link[a].pop(b, None)
            for c in link[a]:
                heapq.heappush(heap, (-strength(*sorted((a, c))), *sorted((a, c))))
        return {x: cls[home[x]] or "new:" + home[x] for x in self.seen}
