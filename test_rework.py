"""python test_rework.py --kit <kit>/round-2 [--seeds 3]: shuffle the process numbers and the log columns of all 18 training and practice companies and check that nothing else changes in the answers.
Files that are sorted by process number are sorted again, so the order of the lines changes too."""

import argparse
import datetime as dt
import json
import os
import random
import re
import shutil
import tempfile
import warnings

import run
from rework.company import Company, pdate, rd
from rework.evidence import Evidence
from rework.staff import People


def files(folder):
    return sorted(os.path.join(d, f) for d, _, names in os.walk(folder) for f in names)


def check_dates():
    for s in (
        *("2027-03-09", "09/03/2027", "20270309", "9 Mar 2027", "09 Mar 2027", "9 March 2027"),
        *("Mar 9, 2027", "March 9, 2027", "9-Mar-2027", "2027/03/09", "09.03.2027", "9th March 2027"),
        *("2027-03-09T08:30:00Z", "2027-03-09 08:30", "20270309T083000", "9 Mar 2027, 8:30", "Mar 9, 2027 08:30 AM"),
    ):
        assert pdate(s, "people.jsonl") == dt.date(2027, 3, 9), s
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        assert pdate(None, "people.jsonl") is None and not said
        assert pdate("next spring", "people.jsonl") is None
        assert "people.jsonl" in str(said[0].message) and "next spring" in str(said[0].message)


def check_teams(folder, model):
    """Told the kind of approver, the staffing code chooses every approved team and reviewer of the company."""
    people = People(Evidence(Company(folder), model))
    kind = rd(f"{folder}/truth/prefs.json")["staffing"]
    for rid, want in rd(f"{folder}/truth/job6.json")["rows"].items():
        q = people.co.requests[rid]
        got = people.pick(q, kind[q["dept"]])
        assert (got["performers"], got["reviewer"]) == (sorted(want["performers"]), want["reviewer"]), (folder, rid)


def renumber(src, dst, seed):
    """Copy a company with its process numbers dealt out again and the columns of each log in another order. Returns new number -> old number."""
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("truth"))
    with open(f"{dst}/processes.jsonl") as f:
        old = [json.loads(line)["pid"] for line in f]
    new = old[:]
    random.Random(seed).shuffle(new)
    swap = dict(zip(old, new))
    for path in files(dst):
        with open(path) as f:
            lines = f.readlines()
        in_order = lines == sorted(lines)
        lines = [re.sub("|".join(rf"\b{re.escape(p)}\b" for p in old), lambda m: swap[m[0]], x) for x in lines]
        lines = sorted(lines) if in_order else lines
        if "/logs/" in path and lines:
            rows = [json.loads(x) for x in lines]
            columns = random.Random(seed).sample(list(rows[0]), len(rows[0]))
            lines = [json.dumps({k: r[k] for k in columns}) + "\n" for r in rows]
        with open(path, "w") as f:
            f.writelines(lines)
    return {b: a for a, b in swap.items()}


def answers(folder, back=None):
    """Every output line, as a set per file, with the old process numbers put back."""
    out = {}
    for path in files(folder):
        with open(path) as f:
            text = f.read()
        if back:
            text = re.sub("|".join(rf"\b{re.escape(p)}\b" for p in back), lambda m: back[m[0]], text)
        out[os.path.relpath(path, folder)] = sorted(text.splitlines()) if path.endswith("l") else json.loads(text)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--kit", required=True)
    parser.add_argument("--seeds", type=int, default=3)
    a = parser.parse_args()
    check_dates()
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json")) as f:
        model = json.load(f)
    companies = [f"{a.kit}/data/{s}/{c}" for s in ("train", "dev") for c in sorted(os.listdir(f"{a.kit}/data/{s}"))]
    different = []
    for source in companies:
        check_teams(source, model)
        for arm in ("full", "off"):
            with tempfile.TemporaryDirectory() as tmp:
                run.solve(source, f"{tmp}/a", model, arm)
                want = answers(f"{tmp}/a")
                for seed in range(a.seeds):
                    back = renumber(source, f"{tmp}/in{seed}", seed)
                    run.solve(f"{tmp}/in{seed}", f"{tmp}/b{seed}", model, arm)
                    got = answers(f"{tmp}/b{seed}", back)
                    moved = [name for name in want.keys() | got.keys() if want.get(name) != got.get(name)]
                    different += [(source[-3:], arm, seed, name) for name in moved]
    assert not different, different
    print(f"{len(companies)} companies: every team as approved once the kind of approver is known")
    print(f"{len(companies)} companies, {a.seeds} shuffles each: same answers whatever the process numbers and the order of the log columns are")
