"""The text of a scanned book, put together from two independent readings of its pages.

The folder of a book holds these files:

    abbyy.gz      the reading that archive.org offers with a scan ("ABBYY GZ"). It knows lines, paragraphs and indents and
                  reads body text well, but it often fails on bold type (it takes r for p and c for e).
    vision.jsonl  the reading made with scans/read_pages.swift. It reads bold type and small capitals well. Every page
                  is there twice: `raw` and `corrected` (with the language correction of macOS).
    words.txt     the words that exist in English, one in a line, in lower case.
    headwords.txt words that other dictionaries of the time explain, in the same form. A headword that both readings got
                  wrong is most probably one of them. Only used for dictionaries.

    copy/         the same two readings of another copy of the same edition, if there is one

Both readings show the same page, so a line is found in both by its position. Where the readings differ, vote() decides by
the words that the book uses. The lines of another copy are found by their words, and agree() decides between the copies.

    paragraphs(folder, known) -> iterator of (page, starts, text)

`known` is a set of words in lower case that exist in English. `starts` tells whether the paragraph is indented, which is
how both dictionaries mark a new entry. Stress marks (exclu'de) stay in the text.
"""
import collections
import difflib
import gzip
import html
import itertools
import json
import math
import os
import re
import statistics
import unicodedata

Line = collections.namedtuple("Line", "left top right bottom text")

ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')
BLOCK = re.compile(r"<block (.*?)>(.*?)</block>", re.S)
PARAGRAPH = re.compile(r"<par(.*?)>(.*?)</par>", re.S)
LINE = re.compile(r"<line (.*?)>(.*?)</line>", re.S)
CHARACTER = re.compile(r"<charParams[^>]*>(.*?)</charParams>", re.S)
WORD = re.compile(r"(?:(?<![^\s(\[])-)?[^\W\d_](?:[^\W\d_]|['’*•])*|\d+")  # an ending such as "-lling" keeps its hyphen
DIVIDED = re.compile(r"\S+[-¬\u00ad]$")
BEGINNING = re.compile(r"[^\s;,.:)\]]+")
SPACE_BEFORE_MARK = re.compile(r"\s+(?=[,;:.!?)\]])")

INDENT = 12  # pixels: a line that begins this much further right than its neighbours is indented
WIDEST_INDENT = 60
ANCHOR = 12  # letters: lines of both readings that begin with the same letters are the same line
WINDOW = 8  # pages: how many surplus pages in a row one of the files may have
REACH = 8  # lines: how far apart a line may be in two copies of a page
OFTEN = 20  # a word that the readings have this often is no misreading
WEIGHTS = 5, 5, 0.5  # of the readings: abbyy.gz, `raw` and `corrected`, which repeats most errors of `raw`
SURE = 3  # more weight when the first two agree, because they seldom make the same error


def plain(word):
    """The word in lower case without stress marks and diacritics."""
    word = unicodedata.normalize("NFD", word)
    return "".join(c for c in word if c.isalpha() or c == "-").lower()


def plain_marks(word, lower=True):
    """The word without diacritics. Other signs stay."""
    word = "".join(c for c in unicodedata.normalize("NFD", word) if not unicodedata.combining(c))
    return word.lower() if lower else word


def signs(text):
    """The text without the signs that a reading makes up. "«" and "<£•" stand for "&", which is hard to read in italics."""
    text = text.translate(str.maketrans("șşțı≥", "ssti "))
    text = re.sub(r"<£\S?(?=\s)|(?<![^\s(])[«£](?=\s)", "&", text)
    text = re.sub(r"(?<!\S)•(?=\w)", "-", text)
    text = re.sub(r"[«»‹›¡¿■„#~^]|(?<!\d)[°%]|(?<!\S)•", "", text)
    return re.sub(r"\s+", " ", text).strip()


def known_words(folder, name="words.txt"):
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def _tokens(text):
    """The words of the text as they are counted. All numbers count as the same word."""
    for word in WORD.findall(text):
        yield "0" if word[0].isdigit() else plain(word)


class Words(dict):
    """{word: how often the book has it}. Words that exist in English but not in the book are there with 0."""

    def __init__(self, known, texts=()):
        super().__init__(dict.fromkeys(known, 0))
        counts = collections.Counter(word for text in texts for word in _tokens(text))
        self.update((word, n) for word, n in counts.items() if n >= OFTEN or word in self)

    def cost(self, text):
        """How unlikely the text is. A rare word costs more than a common one, and a word that does not exist costs most."""
        words = sum(math.log(1e5 / (self[word] + 1)) if word in self else 14 + 0.8 * len(word) for word in _tokens(text))
        return words + 2.3 * len(re.findall(r"\d", text)) + 3 * len(re.findall(r"[\\{}|^~<>*_]", text))


def _spaces(a, b):
    """Positions of the spaces in `a` that correspond to a space in `b`, with that position."""
    out = {}
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n):
            if a[i + k] == " " and b[j + k] == " ":
                out[i + k] = j + k
    return out


def _split(text, positions):
    ends = [*positions, len(text)]
    starts = [0, *(p + 1 for p in positions)]
    return [text[s:e] for s, e in zip(starts, ends)]


def _similar(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def _strange(text, known):
    """How many words of the text do not exist."""
    return sum(len(word) > 1 and word not in known for word in _tokens(text))


def _of_the_same_text(first, other, known):
    """The parts of the reading `other`. Where a run of them shows the text of another line they are empty."""
    out, start = list(other), 0
    for end in range(len(first) + 1):
        if end < len(first) and (first[end] != other[end] or start < end and len(first[end]) < 4):
            continue
        run, other_run = " ".join(first[start:end]), " ".join(other[start:end])
        if len(run) >= 12 and _similar(run, other_run) < 0.55 and _strange(run, known) <= _strange(other_run, known):
            out[start:end] = [""] * (end - start)
        start = end + 1
    return out


def _with_dashes(first, other):
    """The reading `other` with what the second reading often drops: long dashes, and the hyphen at the end of a line."""
    if not other:
        return other
    if "—" in first:
        parts = []
        for tag, i, j, k, n in difflib.SequenceMatcher(None, first, other, autojunk=False).get_opcodes():
            here = other[k:n]
            if tag != "equal" and "—" in first[i:j] and "—" not in here:
                here = here.replace("-", "—", 1) if "-" in here else "—" + here
            parts.append(here)
        other = "".join(parts)
    if DIVIDED.search(first) and other[-1] not in "-¬\u00ad" and _similar(first.split()[-1][:-1], other.split()[-1]) > 0.6:
        other += "-"
    return other


def vote(first, others, known):
    """One line of text from several readings of it, `known` are the Words of the book.

    A part is right when many readings have it and when it consists of words that are common in the book.
    """
    first = SPACE_BEFORE_MARK.sub("", first)
    others = [(_with_dashes(first, SPACE_BEFORE_MARK.sub("", o)), weight) for o, weight in zip(others, WEIGHTS[1:])]
    others = [(o, weight) for o, weight in others if o and _similar(first, o) > 0.6]
    if not others:
        return first
    maps = [_spaces(first, o) for o, _ in others]
    common = sorted(set.intersection(*(set(m) for m in maps)))
    parts = [_split(first, common), *(_split(o, [m[p] for p in common]) for (o, _), m in zip(others, maps))]
    parts[1:] = [_of_the_same_text(parts[0], p, known) for p in parts[1:]]
    out = []
    for readings in zip(*parts):
        votes = collections.Counter()
        for reading, weight in zip(readings, (WEIGHTS[0], *(w for _, w in others))):
            # A reading that is much shorter has missed something there; that is no vote against the first.
            if len(reading) > 0.7 * len(readings[0]):
                votes[reading] += weight
        out.append(_best(votes, votes, known))
    return " ".join(out)


def _best(candidates, votes, known):
    """The most probable of the candidates. `votes` are {reading: weight}; readings with the same letters stand together.

    The votes decide between different letters. They say little about a space, which all readings miss in a tight line.
    """
    together = collections.Counter()
    for reading, weight in votes.items():
        together[_same(reading)] += weight

    def improbable(reading):
        support = together[_same(reading)]
        return known.cost(reading) - support - (SURE if support >= WEIGHTS[0] + WEIGHTS[1] else 0)

    letters = _same(min(candidates, key=improbable))
    return min((c for c in candidates if _same(c) == letters), key=lambda c: known.cost(c) - votes[c] / 2 - _stressed(c))


def _same(text):
    """What readings of the same words have in common: letters and numbers."""
    return re.sub(r"[^a-z\d]", "", plain_marks(text))


def _stressed(text):
    return 3 if re.search(r"\w'\w", text) else 0


def agree(mine, other, readings, known):
    """One line of text from two copies of the book. `readings` are (text, weight) for all the readings of that line."""
    places = _spaces(mine, other)
    cuts = sorted(places)
    parts = _split(mine, cuts), _split(other, [places[p] for p in cuts])
    votes = [collections.Counter() for _ in parts[0]]
    for reading, weight in readings:
        reading = SPACE_BEFORE_MARK.sub("", reading)
        there = _spaces(mine, reading)
        ends = [-1, *(there.get(p) for p in cuts), len(reading)]
        for count, start, end in zip(votes, ends, ends[1:]):
            if start is not None and end is not None:
                count[reading[start + 1:end]] += weight

    out = []
    for a, b, count in zip(parts[0], _of_the_same_text(*parts, known), votes):
        # A part that only lacks something of the other one is worse, however probable it is.
        candidates = [x for x, y in ((a, b), (b, a)) if x and not (len(x) < 0.7 * len(y) and x.strip(" .,;:-") in y)]
        out.append(_best(candidates or [a], count, known))
    return " ".join(out)


def _divided_words(lines, known):
    """The lines with every word that is divided between two of them read as one word."""
    lines = [list(line) for line in lines]
    for line, after in zip(lines, lines[1:]):
        head, tail = DIVIDED.search(line[1]), BEGINNING.match(after[1])
        if not head or not tail or after[0]:
            continue
        votes = collections.Counter({head[0]: 0}), collections.Counter({tail[0]: 0})
        for (_, _, readings), found, count in zip((line, after), (DIVIDED.search, BEGINNING.match), votes):
            for reading, weight in readings:
                part = found(SPACE_BEFORE_MARK.sub("", reading))
                if part:
                    count[part[0]] += weight
        best = min(itertools.product(*votes), key=lambda pair: min(known.cost(pair[0][:-1] + pair[1]), known.cost("".join(pair)))
                   - votes[0][pair[0]] - votes[1][pair[1]] - _stressed("".join(pair)))
        line[1], after[1] = line[1][:head.start()] + best[0], best[1] + after[1][tail.end():]
    return lines


def join(lines, known):
    """Lines as one text. The hyphen at the end of a line stays only when it belongs to the word."""
    out = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        end = re.search(r"([^\s-]*)[-\u00ad¬]$", out)
        if not end:
            out = f"{out} {line}" if out else line
            continue
        head, tail = end.group(1), re.match(r"[^\s;,.:)\]]*", line).group(0)
        whole, parts = plain(head + tail), (plain(head), plain(tail))
        divided = whole in known or not (f"{parts[0]}-{parts[1]}" in known or all(len(p) > 2 and p in known for p in parts)
                                         or head[-1:].islower() and tail[:1].isupper())
        out = (out[:-1] if divided else out) + line
    return re.sub(r"\s+", " ", out)


def _layout(path):
    """The pages of the first reading: for each page a list of columns, a column is a list of (starts, Line)."""
    page = []
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for text in f:
            if "<page " in text:
                page = []
            page.append(text)
            if "</page>" in text:
                yield list(_columns("".join(page)))


def _in_order(xml):
    """The text blocks of a page: what stands above the columns, the left column, the right one, what stands below."""
    size = dict(ATTRIBUTE.findall(re.search(r"<page (.*?)>", xml)[1]))
    width, height = int(size["width"]), int(size["height"])

    def place(block):
        left, top, right, bottom = (int(dict(ATTRIBUTE.findall(block[1]))[side]) for side in "ltrb")
        if top < 0.06 * height and bottom - top < 0.03 * height:
            return 0, 0
        if left < 0.4 * width and right > 0.6 * width:
            return (0 if top < 0.5 * height else 3), top
        return (1 if left + right < width else 2), top

    return sorted((b for b in BLOCK.finditer(xml) if 'blockType="Text"' in b[1]), key=place)


def _columns(xml):
    for block in _in_order(xml):
        column = []
        for paragraph in PARAGRAPH.finditer(block[2]):
            indent = int(dict(ATTRIBUTE.findall(paragraph[1])).get("startIndent", 0))
            for n, line in enumerate(LINE.finditer(paragraph[2])):
                a = dict(ATTRIBUTE.findall(line[1]))
                text = html.unescape("".join(CHARACTER.findall(line[2])))
                if text.strip():
                    column.append((n == 0 and indent >= INDENT,
                                   Line(int(a["l"]), int(a["t"]), int(a["r"]), int(a["b"]), re.sub(r"\s+", " ", text).strip())))
        if column:
            yield column


def _indented(column, n):
    """Whether line `n` begins further right than the lines around it."""
    around = sorted(line.left for _, line in column[max(0, n - 4):n + 5])
    margin = around[len(around) // 3]
    return INDENT <= column[n][1].left - margin <= WIDEST_INDENT


def _heading(line, n):
    """The guide words and the page number in the first lines of a page."""
    return n < 4 and len(line.text) < 30 and not re.search(r"[a-z]{2}", line.text)


def _readings(path):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        yield from map(json.loads, f)


def _bag(texts):
    return set(re.findall(r"[a-z]{4,}", " ".join(texts).lower()))


def _pairs(pages, readings):
    """(page number, columns, reading): the pages of both files that show the same page, matched by their words."""
    bags = [_bag(line.text for column in page for _, line in column) for page in pages]
    if not readings:
        yield from ((n, page, None) for n, page in enumerate(pages, 1))
        return
    start, shift = 0, None
    for reading in sorted(readings, key=lambda r: r["page"]):
        words = _bag(piece[5] for piece in reading["raw"])
        likely = range(len(pages)) if shift is None else range(start, min(len(pages), start + WINDOW))
        best = max(likely, key=lambda i: len(words & bags[i]) / (1 + len(words | bags[i])), default=None)
        if best is None:
            return
        if len(words & bags[best]) < 0.2 * len(words):
            continue  # an empty or ruined page
        start, shift = best + 1, best - reading["page"]
        yield reading["page"], pages[best], reading


def _letters(text):
    return re.sub(r"[^a-z]", "", text.lower())


def _straight(points, factor):
    """(a, b) of the line y = a * x + b through the points, by medians, so that a few wrong points do no harm.

    `factor` is taken for a when the points lie too close together.
    """
    points = sorted(points)
    pairs = zip(points, points[len(points) // 2:])
    slopes = [(y2 - y1) / (x2 - x1) for (x1, y1), (x2, y2) in pairs if x2 - x1 > 100]
    a = statistics.median(slopes) if slopes else factor
    return a, statistics.median(y - a * x for x, y in points)


def _in_place(columns, reading):
    """The pieces of the second reading, `raw` and `corrected`, in the coordinates of the first.

    The two may have read pictures of different size. Lines with the same beginning show how they lie on each other.
    """
    mine, theirs = collections.defaultdict(list), collections.defaultdict(list)
    for column in columns:
        for _, line in column:
            mine[_letters(line.text)[:ANCHOR]].append(line)
    for piece in reading["raw"]:
        theirs[_letters(piece[5])[:ANCHOR]].append(piece)
    same = [(theirs[k][0], mine[k][0]) for k in mine if len(k) == ANCHOR and len(mine[k]) == 1 == len(theirs.get(k, ()))]
    both = [reading["raw"], reading["corrected"]]
    if len(same) < 5:
        return both
    a, b = _straight([((p[1] + p[3]) / 2, (line.top + line.bottom) / 2) for p, line in same], 1)
    c, d = _straight([(p[0], line.left) for p, line in same], a)
    return [[[c * p[0] + d, a * p[1] + b, c * p[2] + d, a * p[3] + b, *p[4:]] for p in pieces] for pieces in both]


def _on_line(line, pieces):
    """The text of the second reading at the place of `line`.

    A piece that is much higher than the line holds the end of one line and the beginning of the next. It is left out.
    """
    middle, height = (line.top + line.bottom) / 2, line.bottom - line.top
    here = [p for p in pieces if abs((p[1] + p[3]) / 2 - middle) < 0.45 * height and p[0] < line.right - 10 and p[2] > line.left + 10
            and p[3] - p[1] < 2.2 * height]
    return " ".join(p[5] for p in sorted(here))


def _lines(columns, reading, known):
    """[(starts a paragraph, text, all readings of it), ...] for the lines of one page."""
    out, count = [], 0
    readings = _in_place(columns, reading) if reading else []
    for column in columns:
        for n, (indent, line) in enumerate(column):
            count += 1
            if not _heading(line, count - 1):
                others = [_on_line(line, pieces) for pieces in readings]
                out.append((indent or _indented(column, n), vote(line.text, others, known), list(zip([line.text, *others], WEIGHTS))))
    return out


def _bad(lines, known):
    """The share of the words on a page that do not exist."""
    text = " ".join(text for _, text, _ in lines)
    return _strange(text, known) / (1 + len(text.split()))


def _compared(mine, other, known):
    """The lines of a page after a comparison with the same page of another copy. A copy that is much better sets the order."""
    if _bad(other, known) < 0.6 * _bad(mine, known):
        mine, other = other, mine
    out, at = [], 0
    for starts, text, readings in mine:
        first = max(0, at - REACH)
        likeness, there = max(((_similar(text, line[1]), -abs(i - at), i) for i, line in enumerate(other[first:at + REACH + 1], first)),
                              default=(0, 0, 0))[::2]
        if likeness > 0.6:
            at, readings = there + 1, readings + other[there][2]
            text = agree(text, other[there][1], readings, known)
        out.append((starts, text, readings))
    return out


def page_paragraphs(page, known, copy=None):
    """(starts, text) for each paragraph of one page. `page` and `copy`, the same page of another copy, are (columns, reading)."""
    lines, starts = [], False
    page = _lines(*page, known)
    for begins, text, _ in _divided_words(_compared(page, _lines(*copy, known), known) if copy else page, known):
        if begins:
            if lines:
                yield starts, join(lines, known)
            lines, starts = [], True
        lines.append(text)
    if lines:
        yield starts, join(lines, known)


def _read(folder):
    return list(_pairs(list(_layout(os.path.join(folder, "abbyy.gz"))), list(_readings(os.path.join(folder, "vision.jsonl")))))


def pages(folder):
    """(page number, page, the same page in the other copy or None), a page is (columns, reading)."""
    copy = os.path.join(folder, "copy")
    others = [(columns, reading) for _, columns, reading in _read(copy)] if os.path.isdir(copy) else []
    bags = [_bag(line.text for column in columns for _, line in column) for columns, _ in others]
    at = None
    for number, columns, reading in _read(folder):
        words = _bag(line.text for column in columns for _, line in column)
        likely = range(len(bags)) if at is None else range(max(0, at - WINDOW), min(len(bags), at + WINDOW))
        best = max(likely, key=lambda i: len(words & bags[i]) / (1 + len(words | bags[i])), default=None)
        same = best is not None and len(words & bags[best]) > 0.35 * len(words | bags[best])
        at = best + 1 if same else at
        yield number, (columns, reading), others[best] if same else None


def words_of(book, known):
    """The Words of a book, `book` are its pages()."""
    texts = []
    for _, *copies in book:
        for columns, reading in filter(None, copies):
            texts += [line.text for column in columns for _, line in column]
            texts += [piece[5] for piece in reading["raw"]] if reading else []
    return Words(known, texts)


def paragraphs(folder, known):
    book = list(pages(folder))
    words = words_of(book, known)
    for number, page, copy in book:
        for starts, text in page_paragraphs(page, words, copy):
            yield number, starts, text
