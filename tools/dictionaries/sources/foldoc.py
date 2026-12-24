"""Parser for The Free On-line Dictionary of Computing (FOLDOC), edited by Denis Howe.

Source: foldoc.txt, the text of the DICT package "foldoc", version of 11 February 2025 (http://foldoc.org/).
Licence: GNU Free Documentation License 1.1 or later. Credit: "The Free On-line Dictionary of Computing,
http://foldoc.org/, Editor Denis Howe".

records(path) reads that one text file. Left out: the 00-database entries at the start, the licence part of the
FOLDOC entry (its description is kept), and all text appended after the dictionary: a Debian glossary under its own
notice, a second copy of the FOLDOC entry and a table of characters.
"""
import html
import re

from .common import clip, entry, sense, tidy

START = "\nFree On-line Dictionary of Computing%%%"
APPENDED = "\nDictionary.debian"
DEFINITION_LIMIT = 1500

LABEL = re.compile(r"<([^<>]*)[<>]\s*")  # the source closes some labels with a "<" by mistake
LABEL_WORDS = re.compile(r"[A-Za-z][A-Za-z' -]*")
# a pronunciation, or several: /bay't*/, /be't*/ or (Commonwealth) /bee't*/ (not a comment such as /* a */)
PRONUNCIATION = re.compile(
    r"/(?!\* )[^/\n]{1,60}/(?:\s*,\s*/(?!\* )[^/\n]{1,60}/|\s+or\s+(?:\([^()\n]*\)\s*)?/(?!\* )[^/\n]{1,60}/)*"
    r"(?=[\s.,;:)]|\Z)")
PRONUNCIATION_IN_TEXT = re.compile(r"/[a-z'*:-]{2,30}/")
DATE = re.compile(r"\(\d[\d-]*\)")
CONTINUES_BODY = re.compile(r"\[?\{|\((?:https?|ftp)://")  # an unindented line that cannot be a name
LINK = re.compile(r'\{(?!")([^{}]*)\}', re.DOTALL)  # a brace quoted as itself, as in "{", is text
ADDRESS_TO_END = re.compile(r"\s*\((?:https?|ftp)://.*$", re.DOTALL)
BARE_ADDRESS = re.compile(r"\(?\s*(?:https?|ftp)://(?:[^\s()\[\]{}]|\([^\s()]*\))*\)?")
ADDRESS = re.compile(r"(?:https?|ftp)://[^\s{}()\[\]]+")
TAG = re.compile(r"<(?:[A-Za-z/!][^<>\s]*(?:\s[^<>]*)?|[^<>\s@]+@[^<>\s]+\.[^<>\s]+)>")  # e-mail, not an emoticon
EMPHASIS_STAR = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]*?\S)\*(?![\w*])")
EMPHASIS_UNDERSCORE = re.compile(r"(?<!\w)_{1,2}(?=\S)([^_\n]*?\S)_{1,2}(?!\w)")
POWER = re.compile(r"(?<=[\w)])\*\*(?=[\w(])")
PRODUCT = re.compile(r"(?<=[\d)])\s*\*\s*(?=[\w(])|(?<=\w)\s\*\s(?=\w|\()|(?<!\w)([a-z])\*(?=[a-z](?=[\s),.;]|\Z))")
ARROWS = (("->", "→"), ("=>", "⇒"), ("<=", "≤"), (">=", "≥"))
SYMBOLS = re.compile(r"[=*|\\#$%^~`+;<>_/]")
EMPTY_BRACKETS = re.compile(r"\(\s*\)|\[\s*\]")
PLACEHOLDER = re.compile(r"\[[^\[\]]*\?\]\.?")  # as in [Summary?], a note that a definition is missing
PLACEHOLDER_IN_TEXT = re.compile(r"\[[^\[\]]*\?\]")


def records(path):
    """(keys, entry) for each entry of foldoc.txt. The keys are the names of the entry, as written in the source."""
    for names, body in entries(read(path)):
        pronunciation, senses = body_senses(body)
        senses = [s for s in senses if s["d"]]
        if senses:
            keys = name_keys(names)
            yield keys, entry(keys[0], senses, pronunciation=pronunciation)


def read(path):
    """The text of the dictionary: the 00-database entries before the FOLDOC entry and the text appended after the
    dictionary are cut off."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    start = text.find(START)
    if start >= 0:
        text = text[start + 1:]
    end = text.find(APPENDED)
    return (text[:end + 1] if end >= 0 else text).split("\n")


def entries(lines):
    """(names, body lines) for each entry. Names are the unindented lines after a blank line. Unindented text that
    follows body text without a blank line, or that closes a link still open in the body, goes on with the body:
    the source wraps link text that way."""
    out, blank = [], True
    for line in lines:
        if not line.strip():
            blank = True
            if out and out[-1][1]:
                out[-1][1].append(line)
        elif line[0] == " ":
            if out:
                out[-1][1].append(line)
            blank = False
        elif out and not out[-1][1] and not blank:
            out[-1][0].append(line)
            blank = False
        elif out and out[-1][1] and (not blank or continues(out[-1][1], line)):
            out[-1][1].append(line)
            blank = False
        else:
            out.append(([line], []))
            blank = False
    return out


def continues(body, line):
    """Whether an unindented line after a blank line is still the body: it closes an open link or starts with one."""
    return (open_link(body) and "}" in line) or CONTINUES_BODY.match(line) is not None


def open_link(body):
    return sum(line.count("{") - line.count("}") for line in body) > 0


def name_keys(names):
    """The names of an entry; a list joined with %%% and wrapped over lines is split again."""
    if any("%%%" in n for n in names):
        names = " ".join(names).split("%%%")
    return list(dict.fromkeys(n.strip() for n in names if n.strip()))


def body_senses(body):
    """(pronunciation, senses) of the body of an entry."""
    texts = join_open_links(prose(body))
    if texts and texts[0].startswith("<introduction>"):
        texts = texts[:1]
    text = "\n\n".join(t for t in texts if not DATE.fullmatch(t))
    pronunciation, text = take_pronunciation(text)
    return pronunciation, [make_sense(part) for part in meanings(text)]


def prose(body):
    """The paragraphs of prose of a body. Code and tables are left out, with a sentence that introduces them."""
    out = []
    for lines in paragraphs(body):
        if is_code(lines):
            if out and out[-1].endswith(":"):
                out.pop()
        else:
            out.append(" ".join(line.strip() for line in lines))
    return out


def paragraphs(body):
    """The lines of each paragraph of a body."""
    out, current = [], []
    for line in body + [""]:
        if line.strip():
            current.append(line)
        elif current:
            out.append(current)
            current = []
    return out


def is_code(lines):
    """Code and tables are indented beyond the three spaces of the body, and a formula indented by four is code only
    when it is full of symbols."""
    indent = max(len(line) - len(line.lstrip(" ")) for line in lines)
    if indent >= 5:
        return True
    text = " ".join(line.strip() for line in lines)
    return indent == 4 and len(SYMBOLS.findall(text)) > 0.1 * len(text)


def join_open_links(paragraphs):
    """Paragraphs that break a link in two (a blank line inside braces) are joined again."""
    out = []
    for text in paragraphs:
        if out and out[-1].count("{") > out[-1].count("}"):
            out[-1] += " " + text
        else:
            out.append(text)
    return out


def take_pronunciation(text):
    """The pronunciation at the start of the text, as in /yoo'niks/, with the schwa written as a schwa. A label
    before it stays in the text."""
    label = LABEL.match(text)
    head = label.group(0) if label else ""
    m = PRONUNCIATION.match(text, len(head))
    if not m:
        return "", text
    return m.group(0).replace("*", "ə"), head + text[m.end():].lstrip(" ;,:")


def meanings(text):
    """The texts of the numbered meanings 1., 2., … in sequence; without numbers the whole text. Text before
    the first number goes with the first meaning."""
    marks, pos = [], 0
    while True:
        m = re.compile(rf"(?<![\w.]){len(marks) + 1}\. ").search(text, pos)
        if not m:
            break
        marks.append(m)
        pos = m.end()
    if not marks:
        return [text]
    ends = [m.start() for m in marks[1:]] + [len(text)]
    parts = [text[m.end():end] for m, end in zip(marks, ends)]
    parts[0] = text[:marks[0].start()] + parts[0]
    return parts


def make_sense(text):
    """One meaning: its labels and its definition, or "See X." when it only names another entry."""
    labels, text = take_labels(text.strip())
    m = re.fullmatch(r"\{([^{}]*)\}\.?", text.strip())
    if m and not re.search(r"(?:https?|ftp)://", m.group(1)):
        return sense("See " + clean(m.group(1)).rstrip(".") + ".", labels)
    d = clean(text)
    if not re.search(r"\w", d) or PLACEHOLDER.fullmatch(d):  # only an address or an editor's question
        d = addresses(text)
    return sense(fit(d), labels)


def addresses(text):
    """The addresses of a meaning that has nothing else: the address is then all there is."""
    return " ".join(a.rstrip(".,;:") for a in ADDRESS.findall(text))


def take_labels(text):
    """The labels at the start of a meaning, as in <programming, operating system>. Not a label: an e-mail address,
    or the label of the introduction page, which is left out."""
    m = LABEL.match(text)
    if not m:
        return [], text
    words = [w.strip() for w in m.group(1).split(",")]
    labels = [w for w in words if LABEL_WORDS.fullmatch(w) and w != "introduction"]
    return labels, text[m.end():]


def link_text(m):
    """The text of a link; the address in it goes, and a link that is only an address goes with it."""
    return ADDRESS_TO_END.sub("", m.group(1)).strip()


def clean(text):
    """Plain text of a piece of body: links, source notes, mark-up and addresses reduced to what the reader needs."""
    text = html.unescape(text)
    text = without_links(text)
    text = as_signs(text)
    return tidy_punctuation(text)


def without_links(text):
    text = LINK.sub(link_text, text)
    text = BARE_ADDRESS.sub(" ", text)
    return TAG.sub(" ", text)


def as_signs(text):
    """Emphasis marks go; products, powers, arrows and comparisons become signs; the schwa of a pronunciation is a
    schwa; editor's questions and braces left by links that do not close go."""
    text = EMPHASIS_STAR.sub(r"\1", text)
    text = EMPHASIS_UNDERSCORE.sub(r"\1", text)
    text = PRONUNCIATION_IN_TEXT.sub(lambda m: m.group(0).replace("*", "ə"), text)
    text = POWER.sub("^", text)
    text = PRODUCT.sub(lambda m: m.group(0).replace("*", "×"), text)
    for old, new in ARROWS:
        text = text.replace(old, new)
    text = PLACEHOLDER_IN_TEXT.sub(" ", text)
    text = re.sub(r'("[{}]")|[{}]', lambda m: m.group(1) or " ", text)  # a brace quoted as itself stays
    return EMPTY_BRACKETS.sub(" ", text)


def tidy_punctuation(text):
    text = re.sub(r"\s*--\s*", " – ", text)
    text = re.sub(r"(?:\s*,)+", ",", text)  # commas left by links that were addresses
    text = re.sub(r"([,;])\s*([.;:!?])", r"\2", text)
    text = tidy(re.sub(r"^[\s.,;:]+", "", text))
    return re.sub(r"(?<!\.)\.\.(?=\s|$)", ".", text)  # a sentence end left before a removed address


def fit(text):
    """The definition clipped to the limit; when the cut comes inside a bracket, the text ends before the bracket."""
    text = clip(text, DEFINITION_LIMIT)
    if not text.endswith("…"):
        return text
    opened = []
    for i, ch in enumerate(text):
        if ch == "(":
            opened.append(i)
        elif ch == ")" and opened:
            opened.pop()
    if opened and opened[-1] > 0:
        return text[:opened[-1]].rstrip(" ,;:") + "…"
    return text
