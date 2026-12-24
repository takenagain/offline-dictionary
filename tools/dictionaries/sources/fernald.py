"""James C. Fernald, English Synonyms and Antonyms (1896, this edition 1914). Public domain.

Source: Project Gutenberg ebook 28900, plain text. `path` is the file pg28900.txt. Only PART I, the groups of
synonyms, is read. Each group has its headword in capitals, the synonyms in columns, the discussion in paragraphs and
optional antonyms, prepositions and cross references. The front matter, the teacher's suggestions after the last group,
PART II, the index and the Gutenberg licence are left out.
"""
import re

from sources.common import entry, sense, tidy, unique

START = "SYNONYMS, ANTONYMS AND PREPOSITIONS."
END = ("SUGGESTIONS TO THE TEACHER.", "PART II.")
LIMIT = 1500
INDENT_OF_QUOTATION = 4
SEPARATOR = re.compile(r"^\s*\*(\s+\*)+\s*$")
HEADWORD = re.compile(r"([A-Z][A-Z' -]*[A-Z])\.?(?:,\s*_([a-z]+)\._)?\.?")
HEADING = re.compile(r"(Synonyms?|Antonyms?|Prepositions?):")
SECTION = {"synonym": "syn", "antonym": "ant", "preposition": "prep"}
POS = {"n": "noun", "v": "verb", "a": "adjective", "adv": "adverb", "conj": "conjunction", "prep": "preposition"}
# Editorial brackets such as [Kant] are kept. Reference codes such as [M.] or [B. & S. '71.] go, and a transcription
# code such as [=a] (a vowel with a mark over it) becomes its letter. A footnote marker such as [A] goes too; a
# footnote paragraph, which starts with one, is a sense labelled "note".
REFERENCE = re.compile(r"\s*\[[^\][a-z]+\]")
FOOTNOTE = re.compile(r"\[[A-Z]\] ")
TRANSCRIPTION = re.compile(r"\[=([a-z])\]")
PARTICLES = {"of", "out", "up"}
CAPITALS = re.compile(r"\b[A-Z][A-Z'-]+\b")
CONNECTIVES = {"AND"}  # in the name of two authors, A. W. AND J. C. HARE
REFERENCE_SENTENCE = re.compile(r"\b(?:See|Compare|see|compare)\s+(?:(?:also|the|synonyms|for|of)\s+)*[A-Z][^.]*")
PART_OF_SPEECH = re.compile(r",?\s*_(n|v|a|adv|conj|prep)\._")
ROMAN = re.compile(r"M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})")


def records(path):
    groups = [blocks for blocks in map(_blocks, _groups(_part_one(_read(path)))) if blocks]
    words = {_heading(blocks[0])[0] for blocks in groups}
    for blocks in groups:
        yield _record(blocks, words)


def _read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read().splitlines()


def _part_one(lines):
    start = next(i for i, line in enumerate(lines) if line.strip() == START) + 1
    end = next(i for i in range(start, len(lines)) if lines[i].strip() in END)
    return lines[start:end]


def _groups(lines):
    group = []
    for line in lines:
        if SEPARATOR.match(line):
            yield group
            group = []
        else:
            group.append(line)
    yield group


def _blocks(lines):
    """The paragraphs of a group: runs of lines between blank lines."""
    out, cur = [], []
    for line in lines:
        if line.strip():
            cur.append(line)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _text(block):
    return " ".join(line.strip() for line in block)


def _indent(line):
    return len(line) - len(line.lstrip())


def _heading(block):
    """The headword in lower case and its part of speech, from a line such as ABSTRACT, _v._"""
    text = _text(block)
    m = HEADWORD.fullmatch(text)
    if not m:
        raise ValueError(f"not a headword: {text[:60]!r}")
    return m.group(1).lower(), POS[m.group(2)] if m.group(2) else ""


def _record(blocks, words):
    word, pos = _heading(blocks[0])
    parts = _parts(blocks[1:])
    syn, syn_refs = _list(parts["syn"], words)
    ant, ant_refs = _list(parts["ant"], words)
    senses = _senses(parts["text"], words)
    prepositions = _plain(" ".join(_text(b) for b in parts["prep"]), words)
    senses += [sense(text, labels=["prepositions"]) for text in _fit(prepositions)]
    senses += [sense(_refer(text, words)) for text in syn_refs + ant_refs]
    return unique([word] + syn), entry(word, senses, pos=pos, synonyms=syn, antonyms=ant)


def _senses(blocks, words):
    """One sense for each paragraph of the discussion, or for each piece of a paragraph that is too long."""
    out = []
    for para in _paragraphs(blocks):
        labels = ["note"] if FOOTNOTE.match(para) else []
        out += [sense(text, labels=labels) for text in _fit(_plain(para, words))]
    return out


def _parts(blocks):
    """Blocks sorted by the heading they follow: discussion (text), synonyms, antonyms and prepositions."""
    parts = {"text": [], "syn": [], "ant": [], "prep": []}
    section = "text"
    for block in blocks:
        heading = HEADING.fullmatch(_text(block)) if len(block) == 1 else None
        if heading:
            section = SECTION[heading.group(1).lower().rstrip("s")]
            continue
        parts[section].append(block)
        if section in ("syn", "ant"):
            section = "text"
    return parts


def _list(blocks, words):
    """The words of a column list, or the sentence that stands in its place (a cross reference)."""
    if not blocks:
        return [], []
    text = _text(blocks[0])
    if re.match(r"(?:[A-Z]|(?:see|compare) )", text):
        return [], [text]
    return [_plain(w, words) for w in _items(blocks[0])], []


def _items(lines):
    """Words of a column list. Cells are separated by two or more spaces. A column is read down, then the next."""
    rows = [re.split(r"\s{2,}", line.strip()) for line in lines]
    return [item for c in range(max(len(r) for r in rows)) for row in rows if c < len(row)
            for item in _cell(row[c])]


def _cell(text):
    """The items of one cell. A comma inside brackets does not separate; a period or quote mark ends an item."""
    items = []
    for item in re.split(r",\s*(?![^(]*\))", text.replace("_", "")):
        item = re.sub(r"^(?:or|and) ", "", item.strip(" .,\""))
        if item:
            items += _alternatives(item)
    return items


def _alternatives(item):
    """The items that a parenthesis in a list stands for. `lay hold of (on, upon)`: the alternatives replace the last
    word. `give notice (of)` and `cover (up)`: a particle is added as a second item. `altho(ugh)`, `wo(e)`: the letters
    in brackets complete a word, so only the whole word is an item. `substance (material)`: two words for one thing."""
    m = re.fullmatch(r"(.*?)(\s*)\(([^()]*)\)", item)
    if not m:
        return [item]
    base, space, inner = m.groups()
    if not space:
        return [base + inner]
    if "," in inner:
        head = base.rsplit(" ", 1)[0]
        return [base] + [f"{head} {alt.strip()}" for alt in inner.split(",")]
    if inner in PARTICLES:
        return [base, f"{base} {inner}"]
    return [base, inner]


def _paragraphs(blocks):
    """Paragraphs as one line each. An indented block, a verse or its attribution, joins the paragraph before it."""
    out = []
    for block in blocks:
        if out and _indent(block[0]) >= INDENT_OF_QUOTATION:
            out[-1] += " " + _text(block)
        else:
            out.append(_text(block))
    return out


def _refer(text, words):
    """A cross reference as a sentence, with a full stop."""
    text = _plain(text, words)
    return text if text.endswith(".") else text + "."


def _part_of_speech(m):
    """`, _v._` as the word in brackets, with a full stop where a new sentence starts after it."""
    end = "." if re.match(r"\s+[A-Z]", m.string[m.end():]) else ""
    return f" ({POS[m.group(1)]}){end}"


def _plain(text, words):
    text = PART_OF_SPEECH.sub(_part_of_speech, text)
    text = REFERENCE.sub("", TRANSCRIPTION.sub(r"\1", text)).replace("_", "")
    text = text.replace("--", "\u2013").replace(" < ", " from ")
    return _quotes(_capitals(tidy(text), words))


def _capitals(text, words):
    """Capitals of a cross reference, and capitals that name a headword of the source, become lower case. Short
    capitals stay, as Roman numerals and abbreviations such as AS. do. Other capitals are names and get title case."""
    text = REFERENCE_SENTENCE.sub(lambda m: CAPITALS.sub(lambda w: w.group(0).lower(), m.group(0)), text)
    return CAPITALS.sub(lambda m: _capital(m.group(0), words), text)


def _capital(word, words):
    if word.lower() in words or word in CONNECTIVES:
        return word.lower()
    return word if len(word) < 3 or ROMAN.fullmatch(word) else word.capitalize()


def _quotes(text):
    """Quotation marks as curly marks. An apostrophe before a year, as in '34, is a closing mark."""
    text = re.sub(r"(^|[\s(\[])\"", "\\1\u201c", text).replace('"', "\u201d")
    text = re.sub(r"(^|[\s(\[])'(?!\d)", "\\1\u2018", text)
    return text.replace("'", "\u2019")


def _fit(text):
    """`text` in pieces of at most LIMIT characters, divided at sentence ends (or at spaces in an overlong sentence)."""
    pieces = []
    for unit in (u for s in _sentences(text) for u in _spaced(s)):
        if pieces and len(pieces[-1]) + 1 + len(unit) <= LIMIT:
            pieces[-1] += " " + unit
        else:
            pieces.append(unit)
    return [p for p in pieces if p]


def _sentences(text):
    """Sentences. A full stop does not end one inside brackets, as in (Gr. ...), nor before a lower-case word,
    as in II. or Ezek. xxi."""
    out = []
    for part in re.split(r"(?<=[.!?])\s+(?=[A-Z\u201c\u2018(\[0-9])", text):
        if out and out[-1].count("(") > out[-1].count(")"):
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def _spaced(sentence):
    """`sentence` as it is, or in pieces at spaces when it is longer than LIMIT."""
    if len(sentence) <= LIMIT:
        return [sentence]
    out, cur = [], ""
    for word in sentence.split(" "):
        if cur and len(cur) + 1 + len(word) > LIMIT:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return out + [cur]
