"""Takes example sentences from the dump of Workplace Stack Exchange.

python3 -I tools/phrases/workplace.py <folder with Posts.xml and Users.xml> <posts.tsv>

Writes one sentence per line: number of the post, sentence, author, number of the author, licence of the post.
Uses posts with a score of 10 or more whose author still has an account. The rules for a good example are rules of
thumb: in a sample of 100 sentences, 88 were good, and the others had a slip of grammar or typing.
"""

import collections
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

MIN_SCORE = 10
WORDS = range(6, 23)

WORD = re.compile(r"[^\W_]+(?:['\u2018\u2019\u02bc][^\W_]+)*")
ABBREVIATIONS = set(
    "mr mrs ms dr prof st jr sr vs etc e.g i.e eg ie inc ltd co corp fig approx dept est gen gov sen rep rev hon jan feb mar "
    "apr jun jul aug sep sept oct nov dec a.m p.m u.s u.k u.n ph.d al cf vol pp p ed eds".split()
)
END = re.compile(r'([.?!]+)(["\u201d\u2019\')]*)\s+(?=["\u201c\u2018\'(]*[A-Z0-9])')
START = re.compile(r'["\u201c\u2018\']?[A-Z]')
STOP = re.compile(r'[.?!]["\u201d\u2019\')]*$')
# Prose has a share of these. Lists, names and code have not.
COMMON = set(
    "a an the i you he she it we they me him her us them my your his its our their this that these those is are was were be been "
    "am do does did have has had will would can could should may might must not to of in on at for with from by about as if when "
    "what who how why where which and or but so there no just than then into up out".split()
)
# Links, markup, cut text, citations and references to something outside the sentence.
OUTSIDE = re.compile(
    r"https?:|www\.|@|[\[\]{}<>|\\*_#=~^\u00a6\u2022\u00a9\u00ae`]|\.\.\.|\u2026|\bet al\b|\bibid\b"
    r"|\([^)]*\b(?:1[89]|20)\d\d[a-z]?\b[^)]*\)"
    r"|\b(?:figures?|tables?|chapters?|sections?|exercises?|appendix|slides?|parts?|units?|steps?)\s+\d"
    r"|\bp\.\s*\d|\bclick\b|\bSee also\b",
    re.I,
)
# A sentence that starts with one of these needs the sentence before it.
LINKING = set(
    "and but or so also however therefore then thus second secondly third thirdly furthermore moreover similarly otherwise "
    "instead again yet because which hence besides additionally likewise nor whereas although though".split()
)
# Slips, chat shorthand and talk about the site itself.
SLIP = re.compile(
    r"\b(?:i|im|dont|doesnt|didnt|cant|wont|isnt|thats|youre|alot|teh|recieve|definately|seperate)\b|\bdid \w+ed\b"
    r"|\b(\w+) \1\b|\s[,.;?!]|,\S*[a-z]{2},?[A-Z]|[?!]{2,}|\b(?:should|could|would) of\b|\bTL;?DR\b|\bEDIT\b|\bOP\b"
    r"|\b(?:upvot|downvot|StackExchange|Stack Exchange|SE\b)|\bthis my\b|^How to\b.*\?$|^(?:[A-Z']{2,} ){3}"
    r"|\b(?:IMO|IMHO|OTOH|BTW|kinda|gonna|wanna)\b|^(?:Subject|Summary|Note|Edit|Update)\s*:"
)


def words(text):
    return [re.sub("[\u2018\u2019\u02bc]", "'", w).lower() for w in WORD.findall(unicodedata.normalize("NFC", text))]


def split(paragraph):
    """The sentences of a paragraph. A full stop after an abbreviation, an initial or a number ends none."""
    last = 0
    for m in END.finditer(paragraph):
        before = paragraph[last : m.start()].split()
        before = before[-1].lstrip("(\"\u201c\u2018'").lower() if before else ""
        if m[1] == "." and (
            before in ABBREVIATIONS
            or re.fullmatch(r"[a-z]|(?:[a-z]\.)+[a-z]|\d+", before)
            or before == "no" and paragraph[m.end()].isdigit()
        ):
            continue
        yield paragraph[last : m.end()].strip()
        last = m.end()
    yield paragraph[last:].strip()


def is_example(text):
    found = words(text)
    return bool(
        len(found) in WORDS
        and START.match(text)
        and STOP.search(text)
        and not OUTSIDE.search(text)
        and text.count("(") == text.count(")")
        and text.count('"') % 2 == 0
        and text.count("\u201c") == text.count("\u201d")
        and not any(c.isalpha() and ord(c) > 0x24F for c in text)
        and sum(w in COMMON or "'" in w for w in found) >= max(1, len(found) * 0.2)
        and sum(len(w) > 1 and w.isupper() for w in text.split()) <= len(found) * 0.3
        and found[0] not in LINKING
        and not SLIP.search(text)
    )


class Prose(HTMLParser):
    """The author's own running text. Quotations, code blocks, headings and tables are left out."""

    BREAK = set("p li div br ul ol tr td hr".split())
    DROP = set("blockquote pre h1 h2 h3 h4 table".split())
    # Part of the sentence is missing or struck out, so the sentence is not used: OUTSIDE has the backquote.
    HOLE = set("code s del strike img sup sub kbd".split())

    def __init__(self):
        super().__init__()
        self.text, self.dropped = [], 0

    def handle_starttag(self, tag, attrs):
        self.dropped += tag in self.DROP
        if tag in self.BREAK | self.DROP:
            self.text.append("\n")
        if tag in self.HOLE:
            self.text.append("`")

    def handle_endtag(self, tag):
        if tag in self.DROP:
            self.dropped = max(0, self.dropped - 1)
        if tag in self.BREAK | self.DROP:
            self.text.append("\n")

    def handle_data(self, data):
        if not self.dropped:
            self.text.append(data.replace("\n", " "))


def rows(path):
    for _, element in ET.iterparse(path):
        if element.tag == "row":
            yield element
        element.clear()


def main():
    folder, out = sys.argv[1:]
    names = {u.get("Id"): " ".join(u.get("DisplayName", "").split()) for u in rows(f"{folder}/Users.xml")}
    count = collections.Counter()
    with open(out, "w", encoding="utf-8", newline="\n") as file:
        for post in rows(f"{folder}/Posts.xml"):
            author, licence = post.get("OwnerUserId"), post.get("ContentLicense")
            # 1 is a question and 2 an answer. Without an author and a licence there is nothing to credit.
            if post.get("PostTypeId") not in ("1", "2") or int(post.get("Score")) < MIN_SCORE:
                continue
            if author in (None, "-1") or not names.get(author) or not licence:
                continue
            prose = Prose()
            prose.feed(post.get("Body"))
            prose.close()
            for paragraph in [post.get("Title") or "", *"".join(prose.text).split("\n")]:
                for text in split(" ".join(paragraph.split())):
                    if is_example(text):
                        file.write("\t".join((post.get("Id"), text, names[author], author, licence)) + "\n")
                        count[licence] += 1
    print(f"{out}: {sum(count.values())} sentences before repeats are dropped, {dict(count)}")


main()
