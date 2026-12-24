"""A Dictionary of Modern English Usage, by H. W. Fowler.

Oxford, Clarendon Press, 1926. Out of copyright. Scan: https://archive.org/details/dictionaryofmode22fowl

    records(folder) -> iterator of (keys, entry)

The folder holds the two readings of the scan and a list of words, see scan.py. Most articles are a word and a remark on it.
The long ones ("Split infinitive", "Hyphens") run over many paragraphs, and every paragraph of the book is indented, so an
article is recognised by its place in the alphabet or by a title in capitals. Each paragraph becomes a sense. Some long articles are lists with an
alphabet of their own ("Technical terms", "French words"); their parts become entries as well.
"""
import collections
import re

from . import scan
from .common import entry, sense, unique
from .concise_oxford import Vocabulary, even, in_order, initials, letters, spellings, Raw

CLASSES = {"n": "noun", "nn": "noun", "v": "verb", "vb": "verb", "vv": "verb", "vbs": "verb", "adj": "adjective", "adjj": "adjective",
           "a": "adjective", "verbs": "verb", "nouns": "noun", "adv": "adverb", "advv": "adverb", "pron": "pronoun", "prep": "preposition", "conj": "conjunction"}
CLASS = re.compile(r"(?!\W* a\.)(?:, ?| \(| )(?:(?:rel|poss|pers|demonstr)\. )?(" + "|".join(sorted(CLASSES, key=len, reverse=True)) + r")\.\)?(?=[ ,&:;]|$)")
MORE_CLASSES = re.compile(r",? ?& (w|" + "|".join(sorted(CLASSES, key=len, reverse=True)) + r")\.(?= )")  # "w." is a misread "vv."
# Words that never belong to a headword when they follow it
GO_ON = re.compile(r"""(?<!&)[ ,]+(?=(?:is|are|was|were|makes?|has|have|had|does|do|did|should|may|might|must|can|cannot|will|would|means?
    |meaning|as|for|in|originally|now|used|implies|seems?|the|this|these|it|when|if|by|with|from|not|being|formerly|properly
    |occurs|takes|became|becomes|belongs|gives|differs?|needs?|exists?|or|and|which|both|usually|often|once|like|though|after|at
    |literally|apart|=|\(=|\()(?![\w'-])|\()""", re.X)
SHORT = set("as at be by do go he if in is it me my no of on or so to up us we".split())
SENTENCE = re.compile(r"[.:;] |[.:;]$")
PLAIN = {"cf": "compare", "opp": "as opposed to", "esp": "especially", "usu": "usually", "pl": "plural", "pi": "plural", "pls": "plurals",
         "arch": "archaic", "colloq": "colloquial", "joc": "jocular", "joe": "jocular", "pron": "pronounce"}
# A short article on the same line as the one before: "roof. Pl. -fs. roomful. Pl. -ls."
RAN_ON = re.compile(r"(?<=[.\d)'\"])(?<!\b[A-Z]\.) (?=([a-z][\w'()-]{2,})(?:, ?-?[a-z][\w'-]+)?(?:,? (?:vb|n|adj)\.?)?(?:[.,] ?(?=[A-Z-])| makes -))")
LIST_SIZE = 8  # an article with so many paragraphs in alphabetical order is a list
CAPITALS = r"-?[A-Z][A-Z'()-]*(?![a-z'])"
TITLE = re.compile(rf"(?=\W?[A-Z]{{2}}|-?[A-Z]+-|-[A-Z]){CAPITALS}(?:(?:,? |,)(?:{CAPITALS}|&(?: ?[cC]\.?)?|'D|\d+(?![.\d])))*")
HEADING = re.compile(r"(?P<title>-?[A-Z][A-Z&' -]{5,}[A-Z])(?:, [a-z]+)? (?:\d{1,3} )?(?:(?P=title)(?:, [a-z]+)? )?")  # at the top of a page
SPACE_OR_EDGE = " ([/–—-"


def signs(text):
    """The text with the signs that the reading of italics and quotation marks got wrong put right."""
    text = re.sub(r"(?<![^\s(])(?:[<cd]f[ce]|d[bc]|6[bc]|<&)(c?)(\.?)(?=[\s,;:.)]|$)", lambda m: "&c" + m[2] if m[1] else "&" + m[2], text)
    text = re.sub(r"\s+", " ", text.replace("{", "(").replace("}", ")").replace("’", "'").replace("‘", "'").replace("''", "'"))
    text = re.sub(r"(\[[^\]\\]{1,30})\\", r"\1]", re.sub(r"(?<=\w)\*", "", text)).replace("*", "'")
    text = re.sub(r"(?<=[.,;!?])\s?\\|\s*\\(?=\s[a-z])", "'", text)
    text = re.sub(r"\s*\\", "'.", text)
    text = re.sub(r">(?=[,.;:)]|$)|[<_]", "", text).replace(">", ",").replace("--", "-")
    return scan.signs(quotes(text.strip()))


def quotes(text):
    """The text with single quotation marks closed up ("' to really understand '") and those without a partner left out."""
    out, opened = "", False
    for i, c in enumerate(text):
        before, after = text[i - 1:i] or " ", text[i + 1:i + 2] or " "
        if c != "'" or before.isalnum() and after.isalnum():
            # The space behind an opening mark goes
            out += "" if c == " " and before == "'" and opened and out[-1:] == "'" and out[-2:-1] in ("", *SPACE_OR_EDGE) else c
            continue
        starts, ends = before in SPACE_OR_EDGE, after in " .,;:)]!?/–—"
        if starts and (not ends or not opened and after == " "):
            out, opened = out + "'", True
        elif opened:
            out, opened = out.rstrip(" ") + "'", False
        elif not ends:
            out += "'"
        else:  # The opening mark was read as something else: "he l died only a week ago'"
            at = max(0, len(out) - 200)
            m = re.search(r"(?<= )[l4•■] (?=[A-Za-z][^']*$)", out[at:])
            if m:
                out = out[:at + m.start()] + "'" + out[at + m.end():].rstrip(" ") + "'"
            elif starts:
                out = out.rstrip(" ")
            elif before == "s":  # "the boys' hats"
                out += "'"
    return out


def head_of(text):
    """(the headword as printed, the rest) or None when a paragraph cannot begin an article."""
    text = re.sub(r"^[^\w'(-]+", "", text)
    if not re.match(r"[^\W\d_]|-[^\W\d_]", text):
        return None
    m = re.match(r"Technical terms(?= of )", text)
    if m:
        return m[0], "", text
    ends = [m for m in (_end_of_sentence(text), GO_ON.search(text)) if m]
    c = CLASS.search(text, 0, 60)
    if c and all(c.start() <= m.start() for m in ends):
        more = MORE_CLASSES.match(text, c.end())
        pos = unique([CLASSES[c[1]], CLASSES.get(more[1], "verb")] if more else [CLASSES[c[1]]])
        return text[:c.start()], " & ".join(pos), text[(more or c).end():]
    if not ends:
        return None
    end = min(ends, key=lambda m: m.start())
    head = text[:end.start()]
    if len(head) > 48 or len(head.split()) > 6:
        return None
    return head, "", text[end.end():] if SENTENCE.match(text, end.start()) else text


def _end_of_sentence(text):
    """The first full stop or colon that does not stand in brackets."""
    return next((m for m in SENTENCE.finditer(text, 0, 200) if text.count("(", 0, m.start()) <= text.count(")", 0, m.start())), None)


def forms_of(head):
    """The spellings in "askance, askant" or "craw-". A title such as "PAIRS & SNARES" is one."""
    head = re.sub(r"\s*&c\.?$| (?:of|in|on|to|with)$| (?:vb|adj|adv|n)\b\.?", "", re.sub(r"(?<=[ ,])\([^)]*\)?", " ", head))
    if re.match(r"[A-Z]{2}[^-]*$", head):
        return [head.strip(" ,.;:'\"")]
    parts = [p.strip(" ,.;:'\"") for p in re.split(r",|;| & | or ", head)]
    parts = [re.sub(r"\s*&c\.?$|(?<=[a-z])(?:Pros|Gram|Rhet|Log|Lit)$|(?<=[a-z])[1-5§]$", "", p) for p in parts]
    parts = [re.sub(r"(?<=[a-z])6$", "é", p) + ("." if re.search(r"(?:^|\s)(?:[A-Za-z]\.)+[A-Za-z]$", p) else "") for p in parts]
    parts = [p for n, p in enumerate(parts) if len(letters(p)) > (n > 0) and not re.fullmatch(r"&?c|adv|adj|then|to", p)]
    if len(parts) > 2 and not re.search("^-|-$", parts[0]):  # "console, bracket, table": the others are examples of its kind
        parts = [p for p in parts if p.startswith("-") or p[0].lower() == parts[0][0].lower()]
    return parts


def keys_of(forms, vocabulary):
    word = re.sub(r"[()]", "", forms[0])
    out = spellings(Raw(0, [word, *forms[1:]], [], ""), word, vocabulary) if len(forms) > 1 else [word]
    for f in forms[1:]:
        if not re.search(r"^-|-$|\(", f) and f not in out:
            out.append(f)
    return unique([*out, *(re.sub(r"\([^)]*\)", "", f) for f in forms if "(" in f)])


def written(word):
    """Titles are printed in capitals."""
    if re.match(r"\W?[A-Z]{2}|-[A-Z]|[A-Z]-", word):
        word = word.lower()
        return word[0].upper() + word[1:] if " " in word and not word.startswith("-") else word
    return word


def one_size(text, vocabulary):
    """Known words that were read partly in capitals: "HyPHENS" is "HYPHENS", "jocosE" is "jocose"."""
    def made(m):
        read = m[0]
        large = len(re.findall("[A-Z]", read))
        known = read.lower() in SHORT if len(read) == 2 else letters(read) in vocabulary.spelled
        if (large == len(re.findall("^[A-Z]", read)) or large == len(read) or not known
                or re.fullmatch(r"[A-Z]{2,}s|(?:un|pan|anti|non|pre|pro|Mc|Mac|De|Le|La|Du)[A-Z][a-z]+", read)):
            return read
        if large > 2 or large == 2 and len(read) < 5:
            return read.upper()
        return read[0] + read[1:].lower() if read[0].isupper() else read.lower()

    return re.sub(r"(?<![\w'])[A-Za-z]{2,}(?![\w'])", made, text)


def prose(text, word, vocabulary):
    text = one_size(text, vocabulary)
    text = re.sub(r"&c\.?(?=\W|$)", "etc.", text).replace("—", " – ")
    text = re.sub(r"\bi\. e\.", "i.e.", re.sub(r"\be\. g\.", "e.g.", re.sub(r"\bP[IL]\.?(?= )", "Pl.", text)))
    text = re.sub(r"-(t|r|l|n|d|m|g|i|e|s|c|v)?urns\b", lambda m: f"-{m[1] or ''}ums", text)
    if word[:1].lower() in "filt":
        text = re.sub(r"(?<![^\s(])/\.(?=[\s,;:)'-]|$)", word[0].lower() + ".", text)  # what italics look like
    text = initials(text, word, vocabulary) if word[:1].isalpha() else text
    text = re.sub(r"(?<![\w.-])([A-Za-z]{2,6})\.(?=[ ,;)])", lambda m: _plain(m[1]) or m[0], text)
    text = re.sub(r"\s+", " ", even(text)).strip(" ,;:")
    text = re.sub(r"^\(?\d{1,2}[.)] ", "", text)
    if not re.search(r"\w", text):
        return ""
    return text[0].upper() + text[1:] + ("" if text[-1] in ".!?)'\"" else ".")


def _plain(short):
    out = PLAIN.get(short.lower())
    return out and (out[0].upper() + out[1:] if short[0].isupper() else out)


def _joined(paragraphs):
    """The text of each paragraph, with the parts that a new page or column cut off."""
    text = ""
    for _, starts, more in paragraphs:
        if text and not starts:
            text = scan.join([text, HEADING.sub("", more, 1) if HEADING.match(more) else more], ())
            continue
        yield text
        text = more
    yield text


def _starts(heads):
    """The positions of the paragraphs that begin an article: the longest run of headwords in alphabetical order."""
    words = [(i, letters(forms_of(h[0])[0])) for i, h in enumerate(heads) if h and forms_of(h[0])]
    often = collections.Counter(word for i, word in words if heads[i][0][0].isupper())  # "Used", "The": beginnings of paragraphs, not of articles
    return in_order([(i, word) for i, word in words if word and (often[word] < 5 or heads[i][0][0].islower())])


def _others(texts, heads, starts):
    """The positions of other paragraphs that begin an article: with a title in capitals, or a little out of order."""
    out, n = [], 0
    for i, text in enumerate(texts):
        while n < len(starts) and starts[n] < i:
            n += 1
        if not heads[i] or n < len(starts) and starts[n] == i:
            continue
        m = TITLE.match(text)
        if m and re.match(r"[.:]| [a-z(]|, [a-z]", text[m.end():]):
            size = 1
        elif text[0].islower() and re.match(r"[.,] ?[A-Z]", text[len(heads[i][0]):]):
            size = 2
        else:
            continue
        first, *around = [letters(forms_of(heads[k][0])[0])[:size] for k in (i, *starts[max(0, n - 1):n], *starts[n:n + 1])]
        if around and around[0] <= first <= around[-1]:
            out.append(i)
    return out


def _divided(text, word, after):
    """The short articles in one paragraph. Their words lie between `word` and `after` in the alphabet."""
    out, begin = [], 0
    for m in RAN_ON.finditer(text, 0, 600):
        found = letters(m[1])
        if word < found <= after and found[:2] == word[:2]:
            out.append(text[begin:m.start()])
            begin, word = m.end(), found
    return [*out, text[begin:]]


def _repeats(text, head, before):
    """Whether a paragraph begins with the title of its own article: "INVERSION. By this is meant", "Inversion, then, is"."""
    word = letters(forms_of(head[0])[0])
    return text[:1].isupper() and any(t[:2].isupper() and letters(forms_of(h[0])[0]) == word for t, h in before)


def articles(paragraphs):
    """[(head, part of speech, [paragraph, ...]), ...] in the order of the book."""
    texts = [signs(t) for t in _joined(paragraphs) if t.strip()]
    heads = [head_of(t) for t in texts]
    heads = [h if h and forms_of(h[0]) else None for h in heads]
    starts = _starts(heads)
    starts = sorted({*starts, *_others(texts, heads, starts)})
    starts = [i for n, i in enumerate(starts) if not (n and _repeats(texts[i], heads[i], [(texts[k], heads[k]) for k in starts[max(0, n - 5):n]]))]
    words = [letters(forms_of(heads[i][0])[0]) for i in starts]
    for i, end, word, after in zip(starts, starts[1:] + [len(texts)], words, words[1:] + ["zzzz"]):
        *short, last = [head_of(t) or (word, "", t) for t in _divided(texts[i], word, after)]
        for head, pos, rest in short:
            yield head, pos, [rest]
        yield last[0], last[1], [last[2], *texts[i + 1:end]]


def parts(title, texts):
    """The parts of an article that is a list with its own alphabet: [(head, part of speech, [text]), ...]"""
    heads = [head_of(t) if n else None for n, t in enumerate(texts)]
    heads = [h if h and len(h[0].split()) < 5 else None for h in heads]
    starts = _starts(heads)
    if len({heads[i][0] for i in starts}) < LIST_SIZE or len(starts) < 0.6 * (len(texts) - 1):
        return texts, []
    out = []
    for i, end in zip(starts, starts[1:] + [len(texts)]):
        head, pos, rest = heads[i]
        out.append((head, pos, [rest, *texts[i + 1:end]]))
    return texts[:starts[0]], out


def build(head, pos, texts, vocabulary, label=None):
    forms = forms_of(head)
    word = written(re.sub(r"[()]", "", forms[0]))
    keys = [k.lower() if k.upper() == k and len(k) > 1 else k for k in keys_of(forms, vocabulary)]
    senses = [sense(t, [label] if label else ()) for t in (prose(t, word, vocabulary) for t in texts) if t]
    return (unique(keys), entry(word, senses, pos)) if senses else None


def entries(paragraphs, known):
    vocabulary = Vocabulary(known)
    main, listed = [], []
    for head, pos, texts in articles(paragraphs):
        own, inside = parts(head, texts)
        main.append((head, pos, own))
        title = written(forms_of(head)[0])
        listed += [(title, *part) for part in inside]
    explained = {(title.lower(), letters(forms_of(head)[0])) for title, head, _, _ in listed}
    for head, pos, texts in main:
        made = build(head, pos, texts, vocabulary)
        if made and not _only_refers(made[1], explained, letters(forms_of(head)[0])):
            yield made
        for title, *part in [x for x in listed if x[0] == written(forms_of(head)[0])]:
            made = build(*part, vocabulary, title.lower())
            if made:
                yield made


def _only_refers(made, explained, word):
    """Whether an entry says no more than "See Technical terms" and the list there explains the word."""
    m = re.fullmatch(r"See ([^.;,]+)\.", made["s"][0]["d"]) if len(made["s"]) == 1 else None
    return m is not None and (m[1].lower(), word) in explained


def records(folder):
    known = scan.known_words(folder)
    return entries(scan.paragraphs(folder, known), known)
