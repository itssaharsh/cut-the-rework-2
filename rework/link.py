"""Find which phrases mean the same by lining up lists that describe the same work: a checklist with its logs, one entity's checklist with the next one's.
A small expectation-maximisation loop: pairs of phrases that keep turning up in matching places gain weight, and better weights give better matches."""

import heapq
from collections import Counter, defaultdict

import numpy as np


def align(bags, places, rounds=7, same=3.0):
    """bags: [(left, right)], items are (action, object, owner[, place in the list]). places: the lists run in the same order, so near places count for more.
    Returns [(left item, right item, confidence)] for the matches it ends with."""
    bags = [b for b in bags if b[1]]
    lefts, rights = [l for L, _ in bags for l in L], [r for _, R in bags for r in R]
    if not lefts:
        return []
    # one flat list of cells, bag by bag and row by row: every right item of a bag against every left item
    row, col, i, j = [], [], 0, 0
    for L, R in bags:
        row.append(np.repeat(np.arange(j, j + len(R)), len(L)))
        col.append(np.tile(np.arange(i, i + len(L)), len(R)))
        i, j = i + len(L), j + len(R)
    row, col = np.concatenate(row), np.concatenate(col)
    owner = np.array([l[2] for l in lefts], object)[col] == np.array([r[2] for r in rights], object)[row]
    bonus = np.where(owner, 2.0 if places else 3.0, 1.0)
    if places:
        bonus /= 1 + np.abs(np.array([l[3] for l in lefts])[col] - np.array([r[3] for r in rights])[row])

    halves = []
    for h in (0, 1):  # actions, then objects
        code = {}
        left = np.array([code.setdefault(l[h], len(code)) for l in lefts])
        right = np.array([code.setdefault(r[h], len(code)) for r in rights])
        n = len(code)
        pairs, cell = np.unique(left[col] * n + right[row], return_inverse=True)
        a, b = pairs // n, pairs % n
        halves.append((left[col], cell, a, same * (a == b) + 0.02, np.bincount(right, minlength=n)[b], n))

    def share(cells, size, M):
        """Scale so that the cells of one line add up to one."""
        t = np.bincount(cells, M, size)
        t[t == 0] = 1
        return M / t[cells]

    x = 1 / np.bincount(row)[row]
    for _ in range(rounds):
        M = bonus
        for left, cell, a, start, often, n in halves:
            together, alone = np.bincount(cell, x), np.bincount(left, x, n)
            M = M * ((together + start) / (alone[a] * often / len(rights) + 0.3))[cell]
        for _ in range(2):  # each line takes about one partner on the other side
            M = share(row, len(rights), share(col, len(lefts), M))
        x = np.where(M > 0.02, M, 0)
    best = []
    for s, e in zip(*(np.searchsorted(row, np.arange(len(rights)), side) for side in ("left", "right"))):
        if e > s:
            k = s + int(M[s:e].argmax())
            best.append((lefts[col[k]], rights[row[k]], float(M[k])))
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
