"""Checks a running phrase-http against the Tatoeba export itself, with none of the Rust code.

python3 -I tools/phrases/check_answers.py <eng_sentences_detailed.tsv> <eng_user_languages.tsv> http://127.0.0.1:8973 [phrases]

Selects and orders the sentences again, takes phrases from random places in them, replaces some words by wildcards, and
compares the total and the first page with a plain text search. The service allows 10 requests a second.
"""

import collections
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from bisect import bisect_right

WORD = re.compile(r"[^\W_]+(?:['\u2018\u2019\u02bc][^\W_]+)*")
FIXED = [
    "enjoy your time off", "enjoy your *", "time off", "looking forward to", "one of the", "at your earliest convenience",
    "don\u2019t worry", "zzzz qqq", "caf\u00e9", "I * you", "the", "* the *", "of the * * *", "to be or not to be", "that that",
]


def words(text):
    return [re.sub("[\u2018\u2019\u02bc]", "'", w).lower() for w in WORD.findall(text)]


def select(sentences, speakers):
    # The details of a speaker can hold line breaks, so some lines are not records.
    fields = (line.rstrip("\n").split("\t") for line in open(speakers, encoding="utf-8", newline="\n"))
    native = {f[2] for f in fields if len(f) > 2 and f[1] == "5"}
    native -= {"\\N", ""}
    seen, rows = set(), []
    for line in open(sentences, encoding="utf-8", newline="\n"):
        number, _, text, author = line.rstrip("\n").split("\t")[:4]
        if author not in native:
            continue
        found = words(text)
        key = " ".join(found)
        if not key or key in seen:
            continue
        seen.add(key)
        n = len(found)
        score = (6 - n if n < 6 else max(0, n - 22)) + (2 if "tom" in found or "mary" in found else 0)
        rows.append((score, int(number), author, text, key))
    rows.sort(key=lambda r: r[:2])
    turns, ranked = collections.Counter(), []
    for score, number, author, text, key in rows:
        ranked.append((score, turns[score, author], number, author, text, key))
        turns[score, author] += 1
    ranked.sort(key=lambda r: r[:3])
    return ranked


def ask(base, query):
    url = f"{base}/v1/search?" + urllib.parse.urlencode({"q": query, "limit": 50})
    while True:
        try:
            return json.load(urllib.request.urlopen(url))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(0.2)


def main():
    rows = select(sys.argv[1], sys.argv[2])
    # One line per sentence, words between single spaces, so a phrase is a plain piece of text.
    text = "".join(f"\n {r[5]} " for r in rows)
    starts = [m.start() for m in re.finditer("\n", text)]
    dice, queries = random.Random(1), list(FIXED)
    while len(queries) < (int(sys.argv[4]) if len(sys.argv) > 4 else 200):
        found = dice.choice(rows)[5].split(" ")
        size = dice.randint(1, 5)
        at = dice.randrange(max(1, len(found) - size + 1))
        phrase = found[at : at + size]
        for i in range(1, len(phrase)):
            if dice.random() < 0.25:
                phrase[i] = "*"
        # More than three wildcards at the end are refused.
        queries.append(re.sub(r"(( \*){3})( \*)+$", r"\1", " ".join(phrase)))

    wrong = 0
    for query in queries:
        parts = query.split()
        pattern = " " + " ".join("[^ \n]+" if p == "*" else re.escape("".join(words(p))) for p in parts) + "(?= )"
        lines = []
        for match in re.finditer(pattern, text):
            line = bisect_right(starts, match.start()) - 1
            if not lines or lines[-1] != line:
                lines.append(line)
        answer = ask(sys.argv[3], query)
        want = [(rows[i][2], rows[i][3], rows[i][4]) for i in lines[:50]]
        got = [(h["id"], h["author"], h["text"]) for h in answer["hits"]]
        marked = all(
            len(words(h["text"].encode("utf-16-le")[2 * h["range"][0] : 2 * h["range"][1]].decode("utf-16-le"))) == len(parts)
            for h in answer["hits"]
        )
        if answer["total"] != len(lines) or got != want or not marked:
            wrong += 1
            print(f"DIFFERENT {query!r}: service {answer['total']}, export {len(lines)}")
    print(f"{len(queries)} phrases over {len(rows)} sentences, {wrong} different")
    sys.exit(wrong > 0)


main()
