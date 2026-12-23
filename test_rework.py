"""python test_rework.py --kit <kit>/round-2: give every process of one practice company a new number and check that nothing changes in the answers."""

import argparse
import json
import os
import random
import re
import shutil
import tempfile

import run


def files(folder):
    return sorted(os.path.join(d, f) for d, _, names in os.walk(folder) for f in names)


def renumber(src, dst):
    """Copy a company with its process numbers dealt out again. Returns new number -> old number."""
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("truth"))
    with open(f"{dst}/processes.jsonl") as f:
        old = [json.loads(line)["pid"] for line in f]
    new = old[:]
    random.Random(1).shuffle(new)
    swap = dict(zip(old, new))
    for path in files(dst):
        with open(path) as f:
            text = f.read()
        with open(path, "w") as f:
            f.write(re.sub("|".join(rf"\b{re.escape(p)}\b" for p in old), lambda m: swap[m[0]], text))
    with open(f"{dst}/processes.jsonl") as f:
        lines = sorted(f)
    with open(f"{dst}/processes.jsonl", "w") as f:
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
    source = f"{parser.parse_args().kit}/data/dev/D01"
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.json")) as f:
        model = json.load(f)
    with tempfile.TemporaryDirectory() as tmp:
        back = renumber(source, f"{tmp}/in")
        run.solve(source, f"{tmp}/a", model)
        run.solve(f"{tmp}/in", f"{tmp}/b", model)
        a, b = answers(f"{tmp}/a"), answers(f"{tmp}/b", back)
    different = [name for name in a if a[name] != b.get(name)]
    assert not different, different
    print("same answers whatever the process numbers are")
