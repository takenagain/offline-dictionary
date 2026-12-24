"""Roget's Thesaurus of English Words and Phrases, 1911 edition, version 1.02 (1991). Public domain.

Source: Project Gutenberg, the 1911 text as Thesaurus-1911 version 1.02, plain text. `path` is the file roget13a.txt,
the main body of the thesaurus. Each head is "#<number>. <Name>. -- N. ..." (the name may follow bracketed glosses,
and the dash may be single or missing). Its indented paragraphs start with a part of speech (N., V., Adj., Adv., Phr.,
Int.). Semicolons separate groups of related words and commas separate the words. The introduction, the section
headings, the page marks, the comments and the paragraphs that stand between a heading and the next head are left out.
"""
import re

from sources.common import clip, entry, sense, tidy

EN_DASH = "\u2013"
LIMIT_DEFINITION = 1500
LIMIT_WORD = 60
LIMIT_SYNONYMS = 40
LIMIT_GLOSS = 40
# The source writes accented letters as control bytes. The names are the letters they stand for in the words.
ACCENTS = {"\x02": "\u00e9", "\x03": "\u00e2", "\x05": "\u00e0", "\x07": "\u00e7", "\x08": "\u00ea"}
# Words to fix before anything else: a lost grave accent, a lost circumflex in a Latin phrase, a typed semicolon.
ACCENT_WORDS = {"cr\x08me": "cr\u00e8me", "prim\x03 facie": "prima facie", "one;s ": "one's "}

POS = {"N": "noun", "V": "verb", "Adj": "adjective", "Adv": "adverb", "Phr": "phrase",
       "Int": "interjection"}
# At the start of a paragraph the source also prints a marker in lower case ("v. gormandize"), and it puts brackets after
# the marker ("Phr[It]. cela se laisse manger", "V[item loaned][coll.]. lend").
MARKER = re.compile(r"(N|V|Adj|Adv|Phr|Int|n|v|adj|adv|phr)(?:\[[^\[\]]*\])*\.+\s*")
# A part of speech marker in the middle of a paragraph, after a word, a bracket, a semicolon or a full stop, but not
# after "&c." (there it is a reference to an adjective or noun) and not after an initial.
INLINE_MARKER = re.compile(
    r"(?<!&c\.)(?<!&c)(?:(?<=[a-z\)\];])|(?<=[a-z]\.)|(?<=[\])]\.)|(?<=\d\.))\s+"
    r"(?=(?:N|V|Adj|Adv|Phr|Int)(?:\[[^\[\]]*\])*\.\s)")
HEAD_START = re.compile(r"^\s*#\d")
UNNUMBERED_HEAD = re.compile(r"^\s*(?:\d+[a-z]?\s+)?[A-Z][\w' ,.()-]*?\s--\s*N\.")
HEAD_NUMBER = re.compile(r"^\s*#?(?:\d+[a-z]?)?\.*\s*")
DASH = re.compile(r"--|\s-\s|-(?=(?:N|V|Adj|Adv|Phr|Int)\.)|\s(?=(?:N|V|Adj|Adv|Phr|Int)\.\s)")
COMMENT = re.compile(r"<--.*?-->", re.S)
COMMENT_MARK = "\x01"  # a comment that stood on its own line leaves a mark: its line is not a blank line
CURLY = re.compile(r"\{[^{}]*\}")
BRACKET = re.compile(r"\[([^\[\]]*)\]")
LEADING_BRACKETS = re.compile(r"^\s*((?:\[[^\[\]]*\]\s*)+)")
SECTION_TITLE = re.compile(r"^\s*(?:\d+\.\s*)?(?:CLASS|SECTION|Section|Class|DIVISION|Division|WORDS|Words)\b")
CAPITALS = re.compile(r"^(?:\d+\.\s*)?[\dA-Z\s.,'()&-]*[A-Z][\dA-Z\s.,'()&-]*$")
NUMBERED_TITLE = re.compile(r"^\d+\.\s+[A-Z][a-z]")
SHORT_LINE = 45
# A verb paragraph that the source prints again in about a hundred heads, as a page head. It belongs to no head.
RUNNING_HEAD = "desire; wish, wish for; be desirous &c. adj. have a longing &c. n.; hope &c. 858."
REFERENCE = re.compile(
    r"&[,:.]*(?:[cexv]\.?|\.)(?:[\s,]*(?:with\s+|of\s+)?(?:adj|adv|n|v)\b\.?)*(?:\s*\d+[a-z]?\b\.?)?", re.I)
# The source prints "7c." for "&c." (the ampersand is lost), and some references are numbers without a word.
OCR_REFERENCE = re.compile(r"\b\d+c\.")
REFERENCE_NUMBER_START = re.compile(r"^\d{1,3}[a-z]?\.?\s+(?=[a-z])")  # "980. bane"
REFERENCE_NUMBER_END = re.compile(r"\s+\d{2,}[a-z]?x?\.?$")  # "painting 556", "go through 360x"
FOOTNOTE_DIGIT = re.compile(r"(?:(?<=[a-z])|(?<=[a-z]\.))\d+\b")  # "xenogenesis1", "misbeliever.1"
# A whole item that is a reference such as "5O8" (the letter O for a zero) or "90la": two digits or more, no word.
BARE_REFERENCE = re.compile(r"\d[\dO]+[a-z]{0,2}")
WRAPPING_QUOTES = re.compile(r'^"([^"]+)"$')
DOUBLED_PREPOSITION = re.compile(r"\b(of|with|to|in|for|on|at|by|from|into|upon)\s+\1\b")
# "see Answer 462" is a reference; "see the light" and "see double" are phrases.
SEE_REFERENCE = re.compile(r"see(?:\s*$|\s+[A-Z]|.*\d)")
AT_REFERENCE = re.compile(r"@[\d.]+[a-z]?\.?")
GREEK = re.compile(r"<gr/(.*?)/(?:gr)?>")
AMERICAN = re.compile(r"U\.\s?S\.?(?:\s+(\w+))?")
MARK = re.compile(r"obs\d*|Lat|Fr|Ger|It|Sp|Grk|Gr|Latin|French|German|Italian|Spanish|Greek|Japanese|contr")
CAPITAL_WORDS = re.compile(r"[A-Z][a-z]*(?: [A-Z][a-z]*)*")
PREPOSITIONS = {"with", "from", "in", "of", "to", "for", "on", "at", "by", "into", "upon", "under", "against",
                "about", "off", "out", "up", "down"}
LABELS = {
    "transitive": "transitive", "trans": "transitive", "intransitive": "intransitive", "obsolete": "obsolete",
    "coll": "colloquial", "vulgar": "vulgar", "vulg": "vulgar", "Med": "medicine", "med": "medicine",
    "Law": "law", "Chem": "chemistry", "Biol": "biology", "Anat": "anatomy", "Gram": "grammar", "Brit": "British",
    "dial": "dialect", "abbr": "abbreviation", "Comp": "computing", "Microbiol": "microbiology",
}


def records(path):
    """(keys, entry) for every word or phrase and part of speech, in the order of its first occurrence."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    found = {}
    for number, head in enumerate(_heads(text)):
        counts = {}
        for pos, para in _positioned(head["paras"]):
            groups = _groups(para)
            if not groups:
                continue
            n = counts.get(pos, 0)
            counts[pos] = n + 1
            name = head["name"] if n == 0 else f"{head['name']} {EN_DASH} {groups[0][0][0]}"
            _add_senses(found, groups, pos, (number, n), name)
    for (word, pos), info in found.items():
        yield [info["w"]], entry(info["w"], info["senses"], pos=pos)


def _add_senses(found, groups, pos, where, name):
    flat = [w for group in groups for w, _ in group]
    for group in groups:
        for word, labels in group:
            info = found.setdefault((word.casefold(), pos), {"w": word, "senses": [], "where": set()})
            if where in info["where"]:
                continue
            info["where"].add(where)
            info["senses"].append(sense(clip(name, LIMIT_DEFINITION), labels=labels,
                                        synonyms=_synonyms(word, group, flat)))


def _synonyms(word, group, flat):
    """The other words of the group, then the other words of the paragraph."""
    own = word.casefold()
    others = [w for j, (w, _) in enumerate(group) if w.casefold() != own]
    rest = [w for w in flat if w.casefold() != own]
    return list(dict.fromkeys(others + rest))[:LIMIT_SYNONYMS]


def _heads(text):
    """Each head as {"name": ..., "paras": [...]}. Text outside a head, and after a section title, is left out."""
    raw = _normal(text).split("\n")
    lines = [line.replace(COMMENT_MARK, " ") for line in raw]
    head = None
    gap = False  # a blank line ended the last paragraph
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if HEAD_START.match(line) or UNNUMBERED_HEAD.match(line):
            if head:
                yield head
            header, i = _header(lines, i)
            head = _new_head(header)
            gap = False
            continue
        i += 1
        if not s:
            gap = gap or COMMENT_MARK not in raw[i - 1]
            continue
        if head is None:
            continue
        if _is_title(lines, i - 1):
            yield head
            head = None
        elif line[:1].isspace() or gap or not head["paras"]:
            head["paras"].append(s)
            gap = False
        else:
            head["paras"][-1] = _join(head["paras"][-1], s)
    if head:
        yield head


def _normal(text):
    """The source text with line ends, accents, obsolete bars and the two typed characters of the source fixed."""
    text = text.replace("\r\n", "\n")
    for before, after in ACCENT_WORDS.items():
        text = text.replace(before, after)
    text = text.translate(str.maketrans(ACCENTS)).replace("|!", "").replace("|", "")
    text = re.sub(r"(?<=[A-Za-z])\$(?=[A-Za-z])", "\u00f1", text)  # "se$or" is "se\u00f1or"
    return CURLY.sub(" ", COMMENT.sub(COMMENT_MARK, text))


def _header(lines, i):
    """The head line joined with the lines after it while its brackets are open, or while it has no dash and the
    next line has one."""
    text = lines[i].strip()
    i += 1
    for _ in range(3):
        if i >= len(lines) or not lines[i].strip():
            break
        opened = text.count("[") > text.count("]")
        if not opened and (DASH.search(HEAD_NUMBER.sub("", text, count=1)) or not DASH.search(lines[i])):
            break
        text = f"{text} {lines[i].strip()}"
        i += 1
    return text, i


def _new_head(line):
    body = HEAD_NUMBER.sub("", line, count=1)
    m = DASH.search(body)
    if m:
        name, rest = body[:m.start()], body[m.end():]
    else:
        name, _, rest = body.partition(". ")
        if not rest:
            name, rest = body, ""
    rest = rest.strip()
    return {"name": _head_name(name), "paras": [rest] if rest else []}


def _head_name(text):
    """Brackets go, a full stop between names becomes a comma, and a number after a name stays with it."""
    parts = [p for p in re.split(r"\.+\s*", tidy(BRACKET.sub(" ", REFERENCE.sub(" ", text)))) if p.strip()]
    name = ""
    for part in parts:
        if not name:
            name = part
        else:
            name = f"{name} {part}" if part.strip().isdigit() else f"{name}, {part}"
    name = tidy(name).strip(" ,;")
    return name[:1].upper() + name[1:]


def _is_title(lines, i):
    """Section titles and sub-titles are not paragraphs. Short lines between blank lines count as titles."""
    s = lines[i].strip()
    if s.startswith("%") or SECTION_TITLE.match(lines[i]) or CAPITALS.match(s) or NUMBERED_TITLE.match(s):
        return True
    if len(s) > SHORT_LINE or MARKER.match(s) or re.search(r"[;,\[\]\".!?]$|[;,\[\]\"]", s):
        return False
    if not re.match(r"[A-Z(\d]", s):
        return False
    before = lines[i - 1].strip() if i else ""
    after = lines[i + 1].strip() if i + 1 < len(lines) else ""
    return not before and not after


def _join(above, line):
    """A line that goes on the paragraph above. A hyphen at the end of the line stays and joins the word."""
    return above + line if re.search(r"[A-Za-z]-$", above) else above + " " + line


def _positioned(paras):
    pos = "noun"
    for para in paras:
        for part in INLINE_MARKER.split(para):
            m = MARKER.match(part)
            if m and part[m.end():].strip() == RUNNING_HEAD:
                continue
            if m:
                pos = POS[m.group(1).capitalize()]
                part = part[m.end():]
            yield pos, part


def _clean(text):
    """Strip mark-up that is not a bracket: Greek, references, obsolete bars, asterisks, italics, and parentheses."""
    text = re.sub(r"\s+", " ", text)
    text = GREEK.sub(r"\1", text).replace("--", " \u2013 ")
    text = OCR_REFERENCE.sub("&c.", text)
    text = AT_REFERENCE.sub(" ", text).replace("|!", "").replace("|", "").replace("_", "")
    text = re.sub(r"\)\s*\d+[a-z]?\b", ")", text)  # "(situation) 183": the number is a reference too
    while True:
        new = re.sub(r"\([^()]*\)", " ", text)
        if new == text:
            break
        text = new
    text = re.sub(r"\([^;]*", " ", text)  # a parenthesis the source never closes runs to the next group
    text = REFERENCE.sub(_reference_gap, text)
    text = re.sub(r"(?<=\w)\*(?=\w)", "-", text).replace("*", " ")
    return re.sub(r"(^|\s)-\s*(?=\w)", r"\1", text)


def _reference_gap(match):
    """A reference ends an item, unless a preposition follows and finishes the phrase ("be pleased &c. adj. with")."""
    following = re.match(r"\s*([A-Za-z]+)", match.string[match.end():])
    return " " if following and following.group(1).lower() in PREPOSITIONS else ", "


def _groups(para):
    """The groups of a paragraph as lists of (word, labels). A bracket at the start of a group labels the groups that
    follow it in the paragraph; a bracket after a word labels that word."""
    labels = []
    groups = []
    for group in _split(_clean(para), ";"):
        m = LEADING_BRACKETS.match(group)
        if m:
            glosses = [g for g in (_gloss(b) for b in BRACKET.findall(m.group(1))) if g]
            if glosses:
                labels = glosses
            group = group[m.end():]
        items = []
        for chunk in _split(group, ","):
            word, own = _item(chunk)
            if word and len(word) <= LIMIT_WORD:
                items.append((word, labels + own))
        if items:
            groups.append(items)
    return groups


def _split(text, sep):
    """Split at `sep` outside quotation marks and outside square brackets. Items also end after an exclamation or a
    question mark followed by a space, as the interjections do."""
    parts, current, depth, quoted = [], [], 0, False
    for i, ch in enumerate(text):
        if ch == '"':
            quoted = not quoted
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth = max(depth - 1, 0)
        current.append(ch)
        ends_sentence = sep == "," and text[i + 1:i + 2].isspace() and (
            ch in "!?" or (ch == "." and text[i + 2:i + 3].islower()))
        if (ch == sep or ends_sentence) and not quoted and depth == 0:
            parts.append("".join(current[:-1]) if ch == sep else "".join(current))
            current = []
    parts.append("".join(current))
    return parts


def _item(chunk):
    """The word of one item and the labels given by its own brackets, or "" when the item is not a word."""
    own = [label for label in (_label(b) for b in BRACKET.findall(chunk)) if label]
    text = _word(tidy(BRACKET.sub(" ", chunk)))
    return (text, own) if text else ("", [])


def _word(text):
    """The word of an item once the references, footnote digits, quotation marks and dashes around it are gone.
    "" when nothing that can stand as a headword is left."""
    text = re.sub(r'(^|\s)"\s+', r'\1"', text)
    text = re.sub(r'\s+"(?=\s|$|[,;:.!?)])', '"', text)
    if SEE_REFERENCE.match(text):
        return ""
    for pattern in (FOOTNOTE_DIGIT, REFERENCE_NUMBER_START, REFERENCE_NUMBER_END):
        text = pattern.sub("", text)
    text = re.sub(r"\s-$", "", text.strip(" ,;:."))  # a dash for the word itself: "bend -" is "bend"
    text = WRAPPING_QUOTES.sub(r"\1", text.strip(" ,;:."))  # a quotation is a phrase: its marks are not in the word
    if text.endswith("-") or BARE_REFERENCE.fullmatch(text):  # "high-" is only the start of a compound
        return ""
    text = DOUBLED_PREPOSITION.sub(r"\1", text)  # "under the head of &c. 75 of" leaves "of" twice
    return text if re.search(r"[A-Za-z]", text) else ""


def _label(bracket):
    """The label of a bracket that names a usage or subject, or None for a mark, an author or a comment."""
    b = bracket.strip(" .,;:")
    if b in LABELS:
        return LABELS[b]
    m = re.match(r"(intransitive|transitive)\b", b)
    if m:
        return m.group(1)
    m = AMERICAN.fullmatch(b)
    if m:
        return "American" + (f" {m.group(1)}" if m.group(1) else "")
    return None


def _gloss(bracket):
    """The label of a bracket at the start of a group: a label or a short lower case gloss, else None."""
    b = REFERENCE.sub(" ", bracket).strip(" .,;:")
    label = _label(b)
    if label or not b or MARK.fullmatch(b) or re.search(r"[\d:@]", b) or len(b) > LIMIT_GLOSS:
        return label
    if CAPITAL_WORDS.fullmatch(b):
        return None
    return b[0].lower() + b[1:]
