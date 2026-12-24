# /// script
# requires-python = ">=3.11"
# dependencies = ["orjson>=3.10"]
# ///
"""Build the packs of the reference dictionaries, whose sources do not change any more.

    uv run build_reference.py --sources <folder> --wiktionary <folder of the unpacked pack wiktionary-en> --out dist \
        --version 2026-12-24 [--base-url https://.../download/dictionaries] [--only gcide,foldoc]

`--sources` has one folder for each pack, named after it. docs/reference-dictionaries.md says where the sources come from
and how to prepare the scanned books. Writes <out>/<packId>.zip and puts the packs into reference.json, which
build_packs.py adds to the catalogue every month. The Wiktionary pack supplies the inflected forms, and the list of words
that the parsers of the scanned books need.
"""
import argparse
import gzip
import importlib
import json
import os
import re

import orjson

from build_packs import BASE_URL, REFERENCE, norm, write_pack

PACKS = {
    "concise-oxford-1911": {
        "module": "concise_oxford",
        "name": "Concise Oxford Dictionary (1911)",
        "license": "Public domain",
        "attribution": "H. W. Fowler and F. G. Fowler, Oxford 1911, impression of 1919. Read from scans at archive.org by "
                       "computer, so a few letters are wrong.",
        "sourceUrl": "https://archive.org/details/con00ciseoxforddicfowlrich",
    },
    "modern-english-usage": {
        "module": "modern_english_usage",
        "name": "Fowler's Modern English Usage (1926)",
        "license": "Public domain",
        "attribution": "H. W. Fowler, Oxford 1926. Read from a scan at archive.org by computer, so a few letters are wrong.",
        "sourceUrl": "https://archive.org/details/dictionaryofmode22fowl",
    },
    "chambers-20c": {
        "module": "chambers",
        "name": "Chambers's Twentieth Century Dictionary (1908)",
        "license": "Public domain",
        "attribution": "Edited by Thomas Davidson, W. & R. Chambers 1908.",
        "sourceUrl": "https://www.gutenberg.org/ebooks/37683",
    },
    "gcide": {
        "module": "gcide",
        "name": "Webster's Dictionary (GCIDE)",
        "license": "GPL-3.0-or-later",
        "attribution": "GNU Collaborative International Dictionary of English 0.54: Webster's Revised Unabridged Dictionary "
                       "of 1913 with additions.",
        "sourceUrl": "https://gcide.gnu.org.ua/",
    },
    "roget-1911": {
        "module": "roget", "file": "roget13a.txt",
        "name": "Roget's Thesaurus (1911)",
        "license": "Public domain",
        "attribution": "Roget's Thesaurus of English Words and Phrases, 1911, prepared by MICRA, Inc.",
        "sourceUrl": "https://www.gutenberg.org/ebooks/22",
    },
    "fernald-synonyms": {
        "module": "fernald", "file": "pg28900.txt",
        "name": "Fernald's Synonyms and Antonyms (1914)",
        "license": "Public domain",
        "attribution": "James C. Fernald, English Synonyms and Antonyms, Funk & Wagnalls 1914.",
        "sourceUrl": "https://www.gutenberg.org/ebooks/28900",
    },
    "foldoc": {
        "module": "foldoc", "file": "foldoc.txt",
        "name": "FOLDOC, Dictionary of Computing",
        "license": "GFDL-1.1-or-later",
        "attribution": "The Free On-line Dictionary of Computing, http://foldoc.org/, Editor Denis Howe.",
        "sourceUrl": "https://foldoc.org/",
    },
}
SCANS = ("concise-oxford-1911", "modern-english-usage")
OF_THE_TIME = ("chambers-20c", "gcide")  # their headwords help to read those of the scans
REFERENCES = 6  # entries that one word may lead to


def by_key(records):
    """The records of a pack, {key: {"e": entries, "f": keys of other entries}}. An entry stands under its first key."""
    recs = {}
    for keys, entry in records:
        first, *others = dict.fromkeys(norm(k) for k in keys)
        recs.setdefault(first, {}).setdefault("e", []).append(entry)
        for key in others:
            _refer(recs, key, [first])
    return recs


def _refer(recs, key, targets):
    has = recs.get(key, {}).get("f", [])
    new = list(dict.fromkeys(has + [t for t in targets if t != key]))[:REFERENCES]
    if new:
        recs.setdefault(key, {})["f"] = new


def add_closed(recs, known):
    """Let words that are written as one today lead to the way the old books write them: "goodbye" to "good-bye"."""
    own = set(recs)
    for key in list(recs):
        for part in ("-", " ", "[ -]"):
            closed = re.sub(rf"(?<=\w){part}(?=\w)", "", key)
            if closed in known and closed not in own:
                _refer(recs, closed, [key] if "e" in recs[key] else recs[key]["f"])


def add_forms(recs, forms):
    """Let the inflected forms, (form, its lemmas), lead to the words that the dictionary explains."""
    for form, lemmas in forms:
        targets = [t for x in lemmas if x in recs for t in ([x] if "e" in recs[x] else recs[x]["f"])]
        _refer(recs, form, targets)


def keys_and_lemmas(pack):
    """(key, keys of the words it is a form of) for every record of an unpacked pack."""
    with open(os.path.join(pack, "manifest.json"), encoding="utf-8") as f:
        blocks = json.load(f)["blocks"]
    for block in blocks:
        with gzip.open(os.path.join(pack, block["file"])) as f:
            for record in orjson.loads(f.read()):
                yield record["k"], record.get("f", [])


def records(pack, sources):
    about = PACKS[pack]
    return importlib.import_module("sources." + about["module"]).records(os.path.join(sources, pack, about.get("file", "")))


def build(packs, sources, known, out, base_url, version):
    """The lines of the catalogue for the packs, which are written to the folder `out`. `known`: see keys_and_lemmas."""
    os.makedirs(out, exist_ok=True)
    made, words = [], {key for key, _ in known}
    for pack in packs:
        recs = by_key(records(pack, sources))
        add_closed(recs, words)
        add_forms(recs, known)
        credit = {k: v for k, v in PACKS[pack].items() if k not in ("module", "file", "name")}
        made.append(write_pack(recs, {"id": pack, "name": PACKS[pack]["name"], "language": "en", "languageName": "English",
                                      "glossLanguage": "en", "version": version, **credit}, out, base_url))
    return made


def write_words(sources, words):
    """The lists of words that the scanned books need, see sources/scan.py. A list that is there stays."""
    lists = {"words.txt": lambda: words, "headwords.txt": lambda: {norm(k) for p in OF_THE_TIME for ks, _ in records(p, sources) for k in ks}}
    for name, get in lists.items():
        missing = [os.path.join(sources, s, name) for s in SCANS if not os.path.exists(os.path.join(sources, s, name))]
        text = "\n".join(sorted(get())) if missing else ""
        for path in missing:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)


def main():
    ap = argparse.ArgumentParser()
    for a in ("--sources", "--wiktionary", "--out", "--version"):
        ap.add_argument(a, required=True)
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--only", default=",".join(PACKS))
    a = ap.parse_args()
    only = a.only.split(",")
    known = list(keys_and_lemmas(a.wiktionary))
    if any(s in only for s in SCANS):
        write_words(a.sources, [key for key, _ in known])
    made = {pack["id"]: pack for pack in build(only, a.sources, known, a.out, a.base_url, a.version)}
    if os.path.exists(REFERENCE):
        with open(REFERENCE, encoding="utf-8") as f:
            made = {**{pack["id"]: pack for pack in json.load(f)}, **made}
    with open(REFERENCE, "w", encoding="utf-8") as f:
        json.dump([made[p] for p in PACKS if p in made], f, ensure_ascii=False, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
