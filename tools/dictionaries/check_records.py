"""Look at what a parser in sources/ makes of its source.

    python3 tools/dictionaries/check_records.py <module> <path> [--sample 20] [--seed 1] [--word abandon ...]

Prints counts, everything that looks like left-over mark-up or a broken entry, and either a random sample or the entries
of the given words.
"""
import argparse
import collections
import importlib
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources.common import PARTS_OF_SPEECH  # noqa: E402

FIELDS = {"w", "p", "i", "o", "s", "y", "a"}
SENSE_FIELDS = {"d", "t", "x", "y", "a"}
LEFT_OVERS = re.compile(r"[<>{}\\]|\[=|\[\)|&[a-z]+;|_|--|\*|%%|\ufffd|[\x00-\x1f]|  ")


def texts(e):
    for k in ("w", "p", "i", "o"):
        if k in e:
            yield k, e[k]
    for k in ("y", "a"):
        for x in e.get(k, ()):
            yield k, x
    for s in e["s"]:
        yield "s.d", s["d"]
        for k in ("t", "x", "y", "a"):
            for x in s.get(k, ()):
                yield "s." + k, x


def problems(keys, e):
    if not keys or any(not isinstance(k, str) or not k.strip() for k in keys):
        yield "empty key"
    if any(len(k) > 80 for k in keys):
        yield "key longer than 80 characters"
    if set(e) - FIELDS or any(set(s) - SENSE_FIELDS for s in e.get("s", ())):
        yield "unknown field"
    if not e.get("w") or not e.get("s") or any(not s.get("d") for s in e["s"]):
        yield "no headword, no sense or an empty definition"
        return
    if "p" in e and not set(re.split(r", | & ", e["p"])) <= PARTS_OF_SPEECH:
        yield f"part of speech {e['p']!r}"
    for where, text in texts(e):
        if not isinstance(text, str):
            yield f"{where} is not text"
            continue
        m = LEFT_OVERS.search(text)
        if m:
            yield f"left-over {m.group(0)!r} in {where}"
        if text != text.strip() or not text:
            yield f"white space or nothing in {where}"
        if text.count("(") != text.count(")") or text.count("[") != text.count("]"):
            yield f"brackets do not match in {where}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module")
    ap.add_argument("path")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--word", nargs="*", default=[])
    a = ap.parse_args()
    recs = list(importlib.import_module("sources." + a.module).records(a.path))
    if a.word:
        want = {w.lower() for w in a.word}
        for keys, e in recs:
            if want & {k.lower() for k in keys}:
                print(json.dumps({"keys": keys, **e}, ensure_ascii=False, indent=1))
        return
    found, first = collections.Counter(), collections.defaultdict(list)
    for keys, e in recs:
        for p in set(problems(keys, e)):
            found[p] += 1
            if len(first[p]) < 4:
                first[p].append(e.get("w", "?"))
    n = len(recs)
    senses = [s for _, e in recs for s in e.get("s", ())]
    print(f"{n} entries, {len({k.lower() for keys, _ in recs for k in keys})} different keys, {len(senses)} senses, "
          f"{sum(len(json.dumps(e, ensure_ascii=False)) for _, e in recs) / 1e6:.1f} MB as JSON")
    print("with", {k: sum(k in e for _, e in recs) for k in ("p", "i", "o", "y", "a")},
          "senses with", {k: sum(k in s for s in senses) for k in ("t", "x", "y", "a")})
    print("parts of speech", collections.Counter(e.get("p", "") for _, e in recs).most_common(25))
    print("labels", collections.Counter(t for s in senses for t in s.get("t", ())).most_common(40))
    print("longest definitions", sorted(((len(s["d"]), e["w"]) for _, e in recs for s in e["s"]), reverse=True)[:8])
    print("problems" if found else "no problems")
    for p, c in found.most_common(40):
        print(f"  {c:6} ({c / n:.2%})  {p}: {first[p]}")
    for keys, e in random.Random(a.seed).sample(recs, min(a.sample, n)):
        print(json.dumps({"keys": keys, **e}, ensure_ascii=False))


if __name__ == "__main__":
    main()
