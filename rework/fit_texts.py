"""Label the training sentences from the approved answers, never by hand, and fit the reader's four open choices."""
from collections import defaultdict
from .company import Company, rd
from .reader import Lexicon, Reader, Texts



def rows_for(path, vocab):
    co = Company(path); rd_ = Reader(co, {"vocab": vocab, "texts": defaultdict(lambda: {"n": {"x": 1}, "c": {}})}); T = f"{path}/truth"
    mp = rd(f"{T}/map.json"); j3 = rd(f"{T}/job3.json")["rows"]; j4 = rd(f"{T}/job4.json"); graph = rd(f"{T}/job7.json")["P"]; out = defaultdict(list); cid = {}
    for r in co.checks:
        if mp["src"].get(r["src"]): cid[(r["pid"], rd_.lex.step(r["name"]))] = mp["src"][r["src"]]
    for r in co.rules:
        if r["source"] == "regulation":
            f = rd_.facts(r); c = cid.get((f["pid"], f["step"]))
            if c: out["rule"].append((rd_.mask(r["text"]), "control" if mp["cid"][c]["control"] and j3[c]["mode"] != "humanize" else "reserved" if j3[c]["mode"] == "humanize" and not mp["cid"][c]["control"] else None))
    for r in co.checks:
        c = mp["src"].get(r["src"]); m = rd_.mask(r["instruction"])
        e = j4[c]["evidence"] if c in j4 and "missing_evidence" not in j4[c]["triggers"] else None
        out["instruction"].append((m, "routine" if c is None else "clear" if j3[c]["mode"] == "automate" else "judge" if e in ("observed", "certified") else None))
    for n in co.notes:
        if n["kind"] == "memo":
            f = rd_.facts(n)
            if f["kind"] == "depends":
                ab, ba = f["a"] in graph.get(f["b"], {}).get("deps", []), f["b"] in graph.get(f["a"], {}).get("deps", [])
                if ab != ba: out["depends"].append((rd_.order(rd_.strip(n["text"])), "p1" if ab else "p2"))
    styles = {(m, x[1]): x[2] for m, xs in rd(f"{T}/job8.json")["events"].items() for x in xs if x[0] == "approver"}
    for m, ev in co.events.items():
        for e in ev:
            f = rd_.facts(e) if e.get("kind") == "memo" else {}
            if f.get("kind") == "approver" and (str(m), f["dept"]) in styles: out["approver"].append((rd_.mask(rd_.strip(e["text"])), styles[(str(m), f["dept"])]))
    return out
