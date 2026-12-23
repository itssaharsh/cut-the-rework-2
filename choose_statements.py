"""Which plain statements should the published model be asked about? Tries a few wordings on the sentence patterns of the 14 training companies, labelled from the approved answers, never by hand.
python choose_statements.py --kit <kit>/round-2"""

import argparse
import itertools
import math
import os
from collections import Counter, defaultdict

from rework.company import Company, rd
from rework.encoder import ANSWERS, ASK, ENCODER, chances
from rework.reader import Reader

BANK = {
    "rule": {
        "control": [
            "This step must not be removed or skipped.",
            "The step is compulsory.",
            "The step has to stay in the process.",
            "It is forbidden to leave this step out.",
        ],
        "reserved": [
            "This step must be done by a human, not by a machine.",
            "Software is not allowed to do this.",
            "A person has to make this decision.",
            "This may not be automated.",
        ],
    },
    "instruction": {
        "clear": [
            "A fixed rule decides this.",
            "There is a clear test with a yes or no answer.",
            "The document is checked against a fixed standard.",
            "No personal opinion is needed to decide.",
        ],
        "judge": [
            "This needs personal judgement.",
            "The answer depends on the situation.",
            "Experience is needed to decide this.",
            "There is no fixed rule for this.",
        ],
        "routine": [
            "Just do the work as usual.",
            "This is a routine task with no decision.",
            "Nothing has to be decided.",
            "The usual way of working applies.",
        ],
    },
    "approver": {
        "pm": [
            "They care about whether a working style fits the task.",
            "How a person works must suit the job.",
            "They look at working style.",
        ],
        "wfm": [
            "They care about who has free time.",
            "They care about who really has the hours available.",
            "Available capacity matters most to them.",
            "They choose people who are not too busy.",
        ],
        "hr": [
            "They care about personal development.",
            "Helping people learn and grow matters most to them.",
            "They look at what the person will learn.",
        ],
        "tech": [
            "They care about proof of skill.",
            "Proven ability matters most to them.",
            "They want evidence that the person can do it.",
        ],
    },
    "depends": {
        "p1": ["Project Alpha must come before Project Beta."],
        "p2": ["Project Beta must come before Project Alpha."],
    },
}


def rows_for(path, vocab):
    co = Company(path)
    rd_ = Reader(co, {"vocab": vocab})
    rd_.ask = lambda task, text: None
    T = f"{path}/truth"
    mp = rd(f"{T}/map.json")
    j3 = rd(f"{T}/job3.json")["rows"]
    j4 = rd(f"{T}/job4.json")
    graph = rd(f"{T}/job7.json")["P"]
    out = defaultdict(list)
    cid = {}
    for r in co.checks:
        if mp["src"].get(r["src"]):
            cid[(r["pid"], rd_.lex.step(r["name"]))] = mp["src"][r["src"]]
    for r in co.rules:
        if r["source"] == "regulation":
            f = rd_.facts(r)
            c = cid.get((f["pid"], f["step"]))
            if c:
                out["rule"].append(
                    (
                        rd_.mask(r["text"]),
                        "control"
                        if mp["cid"][c]["control"] and j3[c]["mode"] != "humanize"
                        else "reserved"
                        if j3[c]["mode"] == "humanize" and not mp["cid"][c]["control"]
                        else None,
                    )
                )
    for r in co.checks:
        c = mp["src"].get(r["src"])
        m = rd_.mask(r["instruction"])
        e = j4[c]["evidence"] if c in j4 and "missing_evidence" not in j4[c]["triggers"] else None
        out["instruction"].append(
            (
                m,
                "routine"
                if c is None
                else "clear"
                if j3[c]["mode"] == "automate"
                else "judge"
                if e in ("observed", "certified")
                else None,
            )
        )
    for n in co.notes:
        if n["kind"] == "memo":
            f = rd_.facts(n)
            if f["kind"] == "depends":
                ab, ba = (
                    f["a"] in graph.get(f["b"], {}).get("deps", []),
                    f["b"] in graph.get(f["a"], {}).get("deps", []),
                )
                if ab != ba:
                    out["depends"].append((rd_.order(rd_.strip(n["text"])), "p1" if ab else "p2"))
    styles = {(m, x[1]): x[2] for m, xs in rd(f"{T}/job8.json")["events"].items() for x in xs if x[0] == "approver"}
    for m, ev in co.events.items():
        for e in ev:
            f = rd_.facts(e) if e.get("kind") == "memo" else {}
            if f.get("kind") == "approver" and (str(m), f["dept"]) in styles:
                out["approver"].append((rd_.mask(rd_.strip(e["text"])), styles[(str(m), f["dept"])]))
    return out


def patterns(kit):
    """{reading: {sentence pattern: answer}}; an instruction pattern must turn up 20 times, the rest are rare."""
    vocab, votes = rd(f"{kit}/baselines/train_vocab.json"), defaultdict(lambda: defaultdict(Counter))
    for c in sorted(os.listdir(f"{kit}/data/train")):
        for task, rows in rows_for(f"{kit}/data/train/{c}", vocab).items():
            for text, answer in rows:
                if answer:
                    votes[task][text][answer] += 1
    return {
        task: {
            t: c.most_common(1)[0][0] for t, c in v.items() if sum(c.values()) >= (20 if task == "instruction" else 1)
        }
        for task, v in votes.items()
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", required=True)
    for task, rows in patterns(ap.parse_args().kit).items():
        bank, results = BANK[task], []
        ASK[task] = [(s, a) for a in ANSWERS[task] for s in bank[a]]
        ENCODER.read(task, rows)
        seen = {t: dict(zip([s for s, _ in ASK[task]], ENCODER.seen[(task, t)])) for t in rows}
        for n in (1, 2):
            for combo in itertools.product(
                *[itertools.combinations(bank[a], min(n, len(bank[a]))) for a in ANSWERS[task]]
            ):
                ASK[task] = [(s, a) for a, c in zip(ANSWERS[task], combo) for s in c]
                right, fit = 0, 0
                for t, y in rows.items():
                    p = dict(zip(ANSWERS[task], chances(task, [seen[t][s] for s, _ in ASK[task]])))
                    right += max(p, key=p.get) == y
                    fit += math.log(p[y]) / len(rows)
                results.append((right, round(fit, 3), combo))
        print(task, len(rows), "patterns")
        [print("  ", *r) for r in sorted(results, reverse=True)[:3]]
