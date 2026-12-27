"""Checks a running phrase-http against the sources of its packs, with none of the Rust code.

python3 -I tools/phrases/check_answers.py <service> <eng_sentences_detailed.tsv> <eng_user_languages.tsv> [<posts.tsv>]

Checks the Tatoeba pack, or the Workplace pack when posts.tsv from workplace.py is there too. Selects and orders the
sentences again, takes 200 phrases from random places in them, replaces some words by wildcards, and compares the total and
the first page with a plain text search. The service allows 10 requests a second.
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


def tatoeba(sentences, speakers):
    # The details of a speaker can hold line breaks, so some lines are not records.
    fields = (line.rstrip("\n").split("\t") for line in open(speakers, encoding="utf-8", newline="\n"))
    native = {f[2] for f in fields if len(f) > 2 and f[1] == "5"}
    native -= {"\\N", ""}
    for line in open(sentences, encoding="utf-8", newline="\n"):
        number, _, text, author = line.rstrip("\n").split("\t")[:4]
        if author in native:
            yield int(number), text, author, {"author": author, "source": f"https://tatoeba.org/en/sentences/show/{number}"}


def workplace(posts):
    site = "https://workplace.stackexchange.com"
    for line in open(posts, encoding="utf-8", newline="\n"):
        number, text, name, user, licence = line.rstrip("\n").split("\t")
        url = f"https://creativecommons.org/licenses/by-sa/{licence[-3:]}/"
        credit = {"author": name, "source": f"{site}/a/{number}", "profile": f"{site}/users/{user}", "license": licence, "licenseUrl": url}
        yield int(number), text, user, credit


def rank(sentences, known=()):
    seen, rows = set(known), []
    for number, text, person, credit in sentences:
        found = words(text)
        key = " ".join(found)
        if not key or key in seen:
            continue
        seen.add(key)
        n = len(found)
        score = (6 - n if n < 6 else max(0, n - 22)) + (2 if "tom" in found or "mary" in found else 0)
        rows.append((score, number, person, {"id": number, "text": text, **credit}, key))
    rows.sort(key=lambda r: r[:2])
    turns, ranked = collections.Counter(), []
    for score, number, person, hit, key in rows:
        ranked.append((score, turns[score, person], number, hit, key))
        turns[score, person] += 1
    ranked.sort(key=lambda r: r[:3])
    return [(hit, key) for *_, hit, key in ranked]


def ask(base, pack, query):
    url = f"{base}/v1/search?" + urllib.parse.urlencode({"q": query, "limit": 50, "pack": pack})
    while True:
        try:
            return json.load(urllib.request.urlopen(url))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(0.2)


def main():
    service, *files = sys.argv[1:]
    pack, rows = "tatoeba-en", rank(tatoeba(*files[:2]))
    if len(files) > 2:
        pack, rows = "workplace-se", rank(workplace(files[2]), {key for _, key in rows})
    # One line per sentence, words between single spaces, so a phrase is a plain piece of text.
    text = "".join(f"\n {key} " for _, key in rows)
    starts = [m.start() for m in re.finditer("\n", text)]
    dice, queries = random.Random(1), list(FIXED)
    while len(queries) < 200:
        found = dice.choice(rows)[1].split(" ")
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
        answer = ask(service, pack, query)
        want = [rows[i][0] for i in lines[:50]]
        got = [{k: v for k, v in h.items() if k != "range"} for h in answer["hits"]]
        marked = all(
            len(words(h["text"].encode("utf-16-le")[2 * h["range"][0] : 2 * h["range"][1]].decode("utf-16-le"))) == len(parts)
            for h in answer["hits"]
        )
        if answer["total"] != len(lines) or got != want or not marked:
            wrong += 1
            print(f"DIFFERENT {query!r}: service {answer['total']}, export {len(lines)}")
    print(f"{pack}: {len(queries)} phrases over {len(rows)} sentences, {wrong} different")
    sys.exit(wrong > 0)


main()
