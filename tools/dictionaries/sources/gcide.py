"""GCIDE: the GNU Collaborative International Dictionary of English, version 0.54 (2024-12-31).

Source: the GNU version of Webster's Revised Unabridged Dictionary (1913) with additions from WordNet 1.5 and from
volunteers, maintained by Patrick Cassidy and Sergey Poznyakoff (gcide.gnu.org.ua). Licence: GPL-3.0-or-later, see
COPYING in the source folder. The path is that folder: it holds the files CIDE.A to CIDE.Z and abbrevn.lst.

The text is SGML-like and was typed by hand, so tags are not always closed. Each paragraph (<p>) is read alone: a tag
that is not closed ends with its paragraph, and an end tag with no opening tag is ignored. Entities such as <acr/ and
escapes of the form backslash, apostrophe and two hex digits become Unicode with the tables below, which were made
from webfont.txt; an entity not in the table is left out. Comments, sources, notes and WordNet references are left out.
"""
import os
import re
import unicodedata

from .common import clip, entry, sense, tidy

# Entities of webfont.txt (and the few others the files use) as Unicode.
ENTITIES = {
    "2dot": "", "3dot": "", "8star": "",
    "?": "", "aacute": "á", "acir": "â",  # "?" is the place-holder of an unreadable character
    "acr": "ă", "add": "ä", "adot": "ȧ",
    "ae": "æ", "AE": "Æ", "aemac": "ǣ",
    "agrave": "à", "ai": "a", "ait": "a",
    "alpha": "α", "ALPHA": "Α", "Alpha": "Α",
    "amac": "ā", "and": "and", "Aquarius": "Aquarius",
    "Aries": "Aries", "aring": "å", "asl": "ā",
    "asper": "", "astascending": "", "astdescending": "",
    "asterism": "", "atil": "ã", "aum": "ä",
    "Aum": "Ä", "bar": "", "beta": "β",
    "BETA": "Β", "Beta": "Β", "bprime": "˝",
    "br": " ", "breve": "˘", "cacute": "ć",
    "Cancer": "Cancer", "Capricorn": "Capricorn", "ccar": "č",
    "Cced": "Ç", "cced": "ç", "chi": "χ",
    "CHI": "Χ", "Chi": "Χ", "colbreak": "",
    "colret": "", "cre": "˘", "Crev": "",
    "csdot": "c̣", "cuberoot": "∛", "dagger": "†",
    "Dagger": "‡", "deg": "°", "dele": "",
    "delta": "δ", "DELTA": "Δ", "Delta": "Δ",
    "digamma": "ϝ", "divide": "÷", "dot": "",
    "downslur": "", "dsdot": "ḍ", "eacute": "é",
    "Eacute": "É", "ecir": "ê", "ecr": "ĕ",
    "edh": "ð", "egrave": "è", "eit": "e",
    "emac": "ē", "epsilon": "ε", "EPSILON": "Ε",
    "Epsilon": "Ε", "esl": "ē", "eta": "η",
    "ETA": "Η", "Eta": "Η", "etil": "ẽ",
    "eum": "ë", "ffllig": "ﬄ", "filig": "ﬁ",
    "flat": "♭", "fllig": "ﬂ", "frac12": "½",
    "frac13": "⅓", "frac14": "¼", "frac16": "⅙",
    "frac18": "⅛", "frac23": "⅔", "frac34": "¾",
    "frac38": "⅜", "frac56": "⅚", "frac58": "⅝",
    "gamma": "γ", "GAMMA": "Γ", "Gamma": "Γ",
    "gt": "greater than", "hand": "☞", "hsdot": "ḥ",
    "iacute": "í", "icir": "î", "icr": "ĭ",
    "igrave": "ì", "iit": "i", "imac": "ī",
    "iota": "ι", "IOTA": "Ι", "Iota": "Ι",
    "iques": "¿", "isl": "ī", "ium": "ï",
    "Jupiter": "Jupiter", "kappa": "κ", "KAPPA": "Κ",
    "Kappa": "Κ", "lambda": "λ", "LAMBDA": "Λ",
    "Lambda": "Λ", "lbrace2": "", "ldquo": "“",
    "Leo": "Leo", "Libra": "Libra", "lsdot": "ḷ",
    "lsquo": "‘", "lt": "less than", "Male": "Male",
    "mdash": "—", "mdot": "ṁ", "Mercury": "Mercury",
    "middot": "•", "min": "′", "msdot": "ṃ",
    "mu": "μ", "MU": "Μ", "Mu": "Μ",
    "nabla": "∇", "natural": "♮", "nbsp": " ",
    "ncir": "", "ndot": "ṅ", "nsdot": "ṇ",
    "nsm": "ṉ", "ntil": "ñ", "Ntil": "Ñ",
    "nu": "ν", "NU": "Ν", "Nu": "Ν",
    "oacute": "ó", "ocar": "ǒ", "ocir": "ô",
    "ocr": "ŏ", "OE": "Œ", "oe": "œ",
    "oemac": "ōē", "ograve": "ò", "oit": "o",
    "omac": "ō", "Omac": "Ō", "omega": "ω",
    "OMEGA": "Ω", "Omega": "Ω", "omicron": "ο",
    "OMICRON": "Ο", "Omicron": "Ο", "oocr": "ŏŏ",
    "oomac": "ōō", "or": "or", "osl": "ō",
    "oum": "ö", "Oum": "Ö", "ounceap": "",
    "para": "¶", "pause": "", "phi": "φ",
    "PHI": "Φ", "Phi": "Φ", "pi": "π",
    "PI": "Π", "Pi": "Π", "Pisces": "Pisces",
    "pound": "£", "prime": "´", "Prime": "″",
    "psi": "ψ", "PSI": "Ψ", "Psi": "Ψ",
    "rarr": "→", "rbrace2": "", "rdquo": "”",
    "rho": "ρ", "RHO": "Ρ", "Rho": "Ρ",
    "root": "√", "rsdot": "ṛ", "Sagittarius": "Sagittarius",
    "schwa": "ə", "Scorpio": "Scorpio", "sec": "˝",
    "sect": "§", "segno": "", "sharp": "♯",
    "sigma": "σ", "SIGMA": "Σ", "Sigma": "Σ",
    "sigmat": "ς", "Sun": "Sun", "tau": "τ",
    "TAU": "Τ", "Tau": "Τ", "Taurus": "Taurus",
    "th": "th", "theta": "θ", "THETA": "Θ",
    "Theta": "Θ", "thorn": "þ", "times": "×",
    "tsdot": "ṭ", "uacute": "ú", "ucir": "û",
    "ucr": "ŭ", "udd": "ü", "ugrave": "ù",
    "uit": "u", "umac": "ū", "umlaut": "¨",
    "upsilon": "υ", "UPSILON": "Υ", "Upsilon": "Υ",
    "upslur": "", "uring": "ů", "usdot": "ụ",
    "usl": "ū", "uum": "ü", "Uum": "Ü",
    "Virgo": "Virgo", "xi": "ξ", "XI": "Ξ",
    "Xi": "Ξ", "ycr": "y̆", "ymac": "ȳ",
    "yogh": "ȝ", "yum": "ÿ", "zdot": "ż",
    "zeta": "ζ", "ZETA": "Ζ", "Zeta": "Ζ",
    "zsdot": "ẓ",
}

# Escapes of webfont.txt as Unicode, by hex code.
ESCAPES = {
    "15": "§", "80": "Ç", "81": "ü", "82": "é",
    "83": "â", "84": "ä", "85": "à", "86": "å",
    "87": "ç", "88": "ê", "89": "ë", "8a": "è",
    "8b": "ï", "8c": "î", "8d": "ì", "8e": "Ä",
    "8f": "Å", "90": "É", "91": "æ", "92": "Æ",
    "93": "ô", "94": "ö", "95": "ò", "96": "û",
    "97": "ù", "98": "ÿ", "99": "Ö", "9a": "Ü",
    "9c": "£", "a0": "á", "a1": "í", "a2": "ó",
    "a3": "ú", "a4": "ñ", "a5": "Ñ", "a6": "⅔",
    "a7": "⅓", "a9": "˝", "ab": "½", "ac": "¼",
    "b4": "↑", "b5": "☞", "b6": "˝", "b7": "´",
    "b8": "”", "ba": "‖", "bc": "§", "bd": "“",
    "be": "ā", "bf": "‘", "c0": "ṉ", "c1": "♯",
    "c2": "♭", "c3": "–", "c4": "―", "c6": "ī",
    "c7": "ē", "c8": "ḍ", "c9": "ṇ", "ca": "ṭ",
    "cb": "ĕ", "cc": "ĭ", "ce": "ŏ", "cf": "‐",
    "d0": "—", "d1": "Œ", "d2": "œ", "d3": "ō",
    "d4": "ū", "d5": "ǒ", "d6": "ǣ", "d7": "ōē",
    "d8": "‖", "dc": "ŭ", "dd": "ă", "de": "˘",
    "df": "ȳ", "e5": "ȧ", "e6": "μ", "eb": "ð",
    "ed": "þ", "ee": "ã", "ef": "ṅ", "f0": "ṛ",
    "f4": "ȝ", "f5": "—", "f6": "÷", "f7": "≈",
    "f8": "°", "f9": "•", "fa": "·", "fb": "√",
}

TOKEN = re.compile(
    r"<(/?)([A-Za-z][A-Za-z0-9]*)>"  # 1: slash of an end tag, 2: tag name
    r"|<([A-Za-z0-9?]+)/"            # 3: entity name, as in <acr/
    r"|\\'([0-9a-f]{2})"             # 4: escape, hex code
    r"|(<[A-Za-z][A-Za-z0-9]* [^<>]*>)"  # 5: a tag with attributes, as a link: left out
    r"|[^<\\]+|[<\\]"                # text, or a lone < or backslash
)
COMMENT = re.compile(r"<--.*?-->", re.S)
NOTE = re.compile(r"<note>.*?</note>", re.S)  # a note may hold paragraph tags of its own
VOID = {"img", "br", "hr"}  # tags with no end tag
# Tags that may run over a paragraph break, as collocation segments do in the source; the others end with the paragraph.
CARRY = {"cs", "usage", "def"}

# Parts of the entry that are not shown: the headword as typed with its marks, editorial and WordNet material.
DROP = {
    "hw", "hwf", "source", "note", "ver", "wnote", "wns", "w16ns", "wn16s", "img", "illust", "illustration",
    "figure", "figcap", "figtitle", "caption", "table", "mtable", "matrix", "matrix2x5", "row", "item", "td", "th",
    "str", "mitem", "colheads", "coltitle", "ttitle", "tabtitle", "headrow", "vmorph", "conjf", "plu", "plw", "pluf",
    "sing", "singw", "singf", "nmorph", "decf", "adjf", "amorph", "mord", "altnpluf", "colf", "ct",
}
# Parts that the parser looks at as a whole, not as text.
ATOMS = {
    "ent", "asp", "altsp", "pos", "pr", "ety", "def", "def2", "cd", "sn", "sd", "q", "qau", "au", "as", "mark", "fld",
    "markp", "syn", "usage", "cs", "wordforms", "altname", "ant",
}
LABEL_TAGS = {"mark", "fld", "markp"}
DEFINITION_SKIP = {"as", "q", "au", "qau", "mark", "fld", "markp", "sn", "sd"}
# Parts that the parser takes from the entry itself, so they are not text of a definition or an example.
NOT_TEXT = {"wordforms", "wf", "def2", "cs", "syn", "usage", "altsp", "asp", "ent", "pr", "ety"}

# Labels: an abbreviation of abbrevn.lst is written out as its first expansion, unless its key is here. Keys are as
# _abbr_key makes them.
LABEL_OVERRIDES = {
    "am": "American", "amer": "American", "com": "commercial", "eng": "English", "colloq": "colloquial",
    "collog": "colloquial", "elec": "electricity", "fig": "figurative", "obs": "obsolete", "poet": "poetic",
    "prov": "provincial", "r": "rare", "scot": "Scottish", "zool": "zoology", "zol": "zoology",
    "ch of eng": "Church of England", "n of eng": "north of England",  # not in abbrevn.lst
}
# Words of a label that keep their capital.
PROPER = {
    "English", "Scottish", "British", "American", "United", "States", "India", "Australia", "Canada", "China",
    "Ireland", "South", "Africa", "Western", "Southern", "Eastern", "Northern", "Roman", "Latin", "Greek", "French",
    "German", "England", "Scotland", "Shakespeare", "Catholic", "Anglican", "Hebrew", "Spanish", "Scots", "Scotch",
    "Jewish", "Italian", "Dutch", "Arabic", "Persian", "Egyptian", "Chinese", "Japanese", "Mexican", "Norse", "Celtic",
    "Christian", "Protestant", "Mexico", "America", "Asia", "Europe", "Italy", "Germany", "Oxford", "Cambridge",
    "Anglo", "Saxon", "Scripture", "Scriptures", "Sanskrit", "Paris",
}

# Parts of speech by the abbreviation before the first "&" or "or", without dots. Verbs are transitive or
# intransitive only when the whole expression says so ("v. t." and not "v. t. & i.").
PARTS = {
    "n": "noun", "n pl": "plural noun", "n sing": "noun", "n fem": "noun", "n masc": "noun", "n f": "noun",
    "n m": "noun", "pl": "plural noun", "sing": "noun", "vb n": "noun", "prop n": "proper noun",
    "pr n": "proper noun", "prop n pl": "proper noun", "a": "adjective", "adj": "adjective",
    "prop a": "adjective", "prop adj": "adjective", "pred a": "adjective", "pred adj": "adjective",
    "adj prenom": "adjective", "p a": "adjective", "superl": "adjective", "compar": "adjective",
    "adv": "adverb", "prep": "preposition", "pron": "pronoun", "poss": "pronoun", "conj": "conjunction",
    "interj": "interjection", "pref": "prefix", "prefix": "prefix", "suff": "suffix", "suffix": "suffix",
    "v": "verb", "v t": "verb", "v i": "verb", "imp": "verb", "3d pers sing pres": "verb", "p p": "participle",
    "p pr": "participle", "pr p": "participle", "phr": "phrase", "art": "article", "abbrev": "abbreviation",
    "num": "numeral", "det": "determiner",
}
TRANSITIVITY = {"v t": "transitive", "v i": "intransitive"}

# Greek transliteration of <grk> text, and its marks: a breathing comes before its letter, the others after it.
GREEK = {
    "a": "α", "b": "β", "g": "γ", "d": "δ", "e": "ε", "z": "ζ", "h": "η", "q": "θ", "i": "ι", "k": "κ",
    "l": "λ", "m": "μ", "n": "ν", "x": "ξ", "o": "ο", "p": "π", "r": "ρ", "s": "σ", "t": "τ", "y": "υ", "u": "υ",
    "f": "φ", "c": "χ", "ch": "χ", "th": "θ", "ph": "φ", "w": "ω", "ps": "ψ",
}
GREEK_MARKS = {
    "'": "\u0313", '"': "\u0314", "`": "\u0301", "~": "\u0300", "^": "\u0342", ":": "\u0308", ",": "\u0345",
}
GREEK_LETTER = re.compile(r"(['\"]?)(th|ph|ch|ps|[A-Za-z])([`~^:,]*)", re.IGNORECASE)

# Source files and their order.
LETTER_FILE = re.compile(r"CIDE\.[A-Z]")


class Node:
    """A tag of the source with the text and tags inside it."""

    __slots__ = ("name", "kids")

    def __init__(self, name):
        self.name = name
        self.kids = []


def records(path):
    """(keys, entry) for every entry of the folder `path`, in the order of the files."""
    with open(os.path.join(path, "abbrevn.lst"), encoding="latin-1") as f:
        abbr = parse_abbreviations(f.read())
    for name in sorted(os.listdir(path)):
        if LETTER_FILE.fullmatch(name):
            with open(os.path.join(path, name), encoding="latin-1") as f:
                yield from parse_text(f.read(), abbr)


def parse_abbreviations(text):
    """Abbreviation key (see _abbr_key) -> its first expansion, from the lines "abbreviation ---- expansion"."""
    abbr = {}
    for line in text.splitlines():
        m = re.match(r"^(\S.*?)\s+-{3,}\s+(\S.*)$", line)
        if not m:
            continue
        # The file has the misprint "Aniquities" for "Antiquities".
        expansion = _plain(m.group(2)).split(",")[0].strip().replace("Aniquities", "Antiquities")
        for key in m.group(1).split(","):
            key = _abbr_key(_plain(key).split())
            if key:
                abbr.setdefault(key, expansion)
    abbr.update(LABEL_OVERRIDES)
    return abbr


def _abbr_key(words):
    """Words of an abbreviation as a key: lower case, without dots, commas and marks ("Prov. Eng." -> "prov eng")."""
    return " ".join(k for k in (re.sub(r"[^a-z0-9]", "", w.lower()) for w in words) if k)


def parse_text(text, abbr):
    """(keys, entry) for the entries in `text`, one file of the source."""
    text = NOTE.sub("", COMMENT.sub("", text))
    group = None
    for chunk in text.split("<p>")[1:]:
        if "<ent>" in chunk:
            if group:
                yield from _entry_records("<p>" + "<p>".join(group), abbr)
            group = []
        if group is not None:
            group.append(chunk)
    if group:
        yield from _entry_records("<p>" + "<p>".join(group), abbr)


def _entry_records(text, abbr):
    """The records of one entry: the headword with its variants, then the second parts and phrases."""
    items = _flatten(_parse(text).kids)
    index = _index(items)
    heads = [_key(_text(n)) for n in index.get("ent", [])]
    if not heads:
        return []
    keys = heads + [_key(_text(n)) for n in index.get("asp", [])] + [_key(_text(n)) for n in index.get("wf", [])]
    pos_node = next((n for n in items if isinstance(n, Node) and n.name == "pos"), None)
    pos, transitive = _part_of_speech(_text(pos_node)) if pos_node else ("", [])
    prs, etys = index.get("pr", []), index.get("ety", [])
    pronunciation = _pronunciation(_text(prs[0])) if prs else ""
    origin = clip(_origin(_text(etys[0])), 500) if etys else ""
    synonyms, discussions = [], []
    for node in index.get("syn", []):
        words, discussion = _synonyms(_text(node, {"usage"}))
        synonyms += words
        discussions += [discussion] if discussion else []
    synonyms = [w for w in synonyms if w.lower() != heads[0].lower()]
    antonyms = [_text(n) for n in index.get("ant", [])]
    senses = _senses(items, transitive, abbr)
    senses += [{"d": d, "labels": ["usage"], "examples": [], "synonyms": []} for d in discussions]
    out = []
    if senses:
        out.append((_unique(keys), entry(heads[0], [_sense(s) for s in senses], pos=pos,
                                         pronunciation=pronunciation, origin=origin,
                                         synonyms=synonyms, antonyms=antonyms)))
    for node in index.get("def2", []):
        out.extend(_second_part(node, heads[0], abbr))
    for node in index.get("cs", []):
        out.extend(_phrase_records(node, heads[0], abbr))
    return out


def _index(items):
    """The tags of the items, by name, in document order."""
    index = {}

    def walk(kids):
        for kid in kids:
            if isinstance(kid, Node):
                index.setdefault(kid.name, []).append(kid)
                walk(kid.kids)

    walk(items)
    return index


def _second_part(node, head, abbr):
    """A second part of speech with the same spelling (def2) is a record of its own."""
    hw = _find(node, ("hw",))
    name = _key(_text(hw[0])) if hw else head
    poses = _find(node, ("pos",))
    pos, transitive = _part_of_speech(_text(poses[0])) if poses else ("", [])
    senses = _senses(_flatten(node.kids), transitive, abbr)
    if not senses:
        return []
    return [([name], entry(name, [_sense(s) for s in senses], pos=pos))]


def _phrase_records(cs, head, abbr):
    """Collocations with their own definitions become entries of their own, keyed by the phrase."""
    phrases, keys, senses = [], [], []
    state = {"labels": [], "after_cd": False}

    def flush():
        good = [s for s in senses if s["d"]]
        if keys and good:
            phrases.append((list(keys), entry(keys[0], [_sense(s) for s in good])))
        keys.clear()
        senses.clear()

    def walk(node):
        for kid in node.kids:
            if isinstance(kid, str):
                continue
            if kid.name == "col":
                if senses:
                    flush()
                phrase = _phrase(kid, head)
                if phrase:
                    keys.append(phrase)
                state["after_cd"] = False
            elif kid.name == "cd":
                senses.append(_sense_of(kid, state["labels"], abbr))
                state["labels"] = []
                state["after_cd"] = True
            elif kid.name in LABEL_TAGS:
                label = _label(_text(kid), abbr)
                if state["after_cd"] and senses and label:
                    senses[-1]["labels"].append(label)
                elif label:
                    state["labels"].append(label)
            elif kid.name != "sd":
                walk(kid)

    walk(cs)
    flush()
    return phrases


class _Senses:
    """The numbered senses of one entry, built from its items in document order."""

    def __init__(self, transitive, abbr):
        self.transitive = transitive
        self.abbr = abbr
        self.out = []
        self.group = []      # labels of the numbered sense, shared by all its definitions
        self.started = False  # a definition has come in the numbered sense
        self.pending = []    # labels for the next definition
        self.loose = []      # examples before any definition
        self.last = None     # the last sense
        self.quote = None    # the last quotation, until its author comes

    def new_group(self):
        self.group, self.started = [], False

    def context(self, run):
        """Plain text before the first definition of a numbered sense is its label, as in "Of voluntary action:"."""
        label = _label(run, self.abbr) if not self.started and any(c.isalpha() for c in run) else ""
        if label:
            self.group.append(label)

    def add_definition(self, node, run):
        self.context(run)
        self.started = True
        s = _sense_of(node, self.transitive + self.group + self.pending, self.abbr)
        s["examples"] = self.loose + s["examples"]
        self.loose, self.pending = [], []
        self.out.append(s)
        self.last, self.quote = s, None

    def label(self, text, next_is_definition):
        label = _label(text, self.abbr)
        if not label:
            return
        if not self.started:
            self.group.append(label)
        elif next_is_definition or self.last is None:
            self.pending.append(label)
        else:
            self.last["labels"].append(label)

    def attach(self, example):
        (self.last["examples"] if self.last else self.loose).append(example)

    def quotation(self, node):
        self.quote = {"text": _text(node, {"qau", "au"}), "author": ""}
        self.attach(self.quote)

    def author(self, name, run):
        if any(c.isalpha() for c in run):
            # a quotation in plain text before its author
            self.attach({"text": _clean(run).strip(" \"“”"), "author": name})
            self.quote = None
        elif self.quote is not None and not self.quote["author"]:
            self.quote["author"] = name
            self.quote = None

    def usage(self, text):
        text = re.sub(r"^[\s–-]+", "", text)  # the source starts some usage texts with "--"
        if any(c.isalpha() for c in text):
            self.last = {"d": text, "labels": ["usage"], "examples": [], "synonyms": []}
            self.out.append(self.last)

    def synonym(self, text):
        if self.last:
            self.last["synonyms"].append(text)


def _senses(items, transitive, abbr):
    st = _Senses(transitive, abbr)
    run = []
    for i, item in enumerate(items):
        if isinstance(item, str):
            run.append(item)
            continue
        text, run = "".join(run), []
        name = item.name
        if name == "sn":
            st.new_group()
        elif name == "sd":
            st.context(text)
        elif name in ("def", "cd"):
            st.add_definition(item, text)
        elif name in LABEL_TAGS:
            st.label(_text(item), _next_is_definition(items, i))
        elif name == "q":
            st.quotation(item)
        elif name in ("au", "qau"):
            st.author(_text(item), text if name == "au" else "")
        elif name == "as":
            st.attach({"text": _text(item), "author": ""})
        elif name == "altname":
            st.synonym(_text(item))
        elif name == "usage":
            st.usage(_text(item))
        elif name == "syn":
            for usage in _find(item, ("usage",)):
                st.usage(_text(usage))
    return [s for s in st.out if s["d"]]


def _next_is_definition(items, i):
    j = i + 1
    while j < len(items) and isinstance(items[j], str) and not items[j].strip():
        j += 1
    return j < len(items) and isinstance(items[j], Node) and items[j].name == "def"


def _sense_of(node, labels, abbr):
    """A definition, with its labels, examples and synonyms; the parts inside it are taken out of its text."""
    return {
        "d": _text(node, DEFINITION_SKIP).strip(" :;,"),
        "labels": list(labels) + [_label(_text(n), abbr) for n in _find(node, LABEL_TAGS)],
        "examples": [{"text": _text(n, {"qau", "au"}), "author": ""} for n in _find(node, ("as", "q"))],
        "synonyms": [_text(n) for n in _find(node, ("altname",))],
    }


def _sense(s):
    examples = []
    for x in s["examples"]:
        example = _example(x)
        if example:
            examples.append(example)
    definition = clip(s["d"], 1500)
    if definition and definition[-1] not in ".!?…)”\"":
        definition += "."
    return sense(definition, labels=[t for t in s["labels"] if t], examples=examples[:2], synonyms=s["synonyms"])


def _example(x):
    author = x["author"].rstrip(".").strip()
    if "http" in author:
        author = ""
    body = clip(x["text"], 250 - len(author) - 3 if author else 250)
    if not body:
        return ""
    return f"{body} ({author})" if author else body


def _part_of_speech(raw):
    """Part of speech and transitivity labels of a <pos> text such as "v. t." or "n. pl."."""
    text = tidy(raw)
    whole = " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())
    first = " ".join(re.sub(r"[^a-z0-9 ]", " ", re.split(r" (?:&|or) ", text)[0].lower()).split())
    return PARTS.get(first, ""), ([TRANSITIVITY[whole]] if whole in TRANSITIVITY else [])


def _label(text, abbr):
    """A label written out: "Bot." -> "botany", "Obs. or R." -> "obsolete or rare", "Prov. Eng. & Scot." ->
    "provincial English and Scottish". A word without a dot is not an abbreviation: "Cant" is "cant"."""
    text = re.sub(r"\bU\. ?S\.", "United States", _clean(text))
    words = re.sub(r"\.(?=[A-Za-z])", ". ", text).replace(",", " , ").strip(" []():;").split()
    out, i = [], 0
    while i < len(words):
        piece, taken = _label_piece(words[i:], abbr)
        out.append(piece)
        i += taken
    return tidy(" ".join(out))


def _label_piece(words, abbr):
    """The label of the first words and how many words it takes: the longest abbreviation of them, if any."""
    for n in (3, 2, 1):
        group = words[:n]
        if len(group) == n and _may_abbreviate(group) and _abbr_key(group) in abbr:
            return " ".join(_small(w) for w in abbr[_abbr_key(group)].split()), n
    word = words[0]
    if word in ("&", ","):
        return ("and" if word == "&" else ","), 1
    return _small(word.rstrip(".")), 1


def _may_abbreviate(group):
    """Only a word with a dot is an abbreviation, or one of LABEL_OVERRIDES; a group of words is one unless it has a
    conjunction or a comma."""
    if set(group) & {"&", ","}:
        return False
    return len(group) > 1 or group[0].endswith(".") or _abbr_key(group) in LABEL_OVERRIDES


def _small(word):
    """A word of a label in lower case, unless it is a proper name."""
    return word if word in PROPER else word.lower()


def _phrase(col, head):
    return _key(_text(col).replace("≈", head))


def _pronunciation(text):
    text = re.sub(r"[;,]?\s*\b\d+\b|\(#\)", "", text).strip()  # numbered references to the introduction
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    text = text.replace("(", "").replace(")", "").replace("*", "·").replace('"', "").replace("`", "")
    return tidy(text) if any(c.isalpha() for c in text) else ""


def _origin(text):
    """The etymology without its brackets; the numbers of the roots (a root mark and a number, as in Whitney's list)
    are left out."""
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return tidy(re.sub(r"\s*√\s*\d+\.?\s*", " ", text))


def _synonyms(text):
    """The words of a "Syn." list, and the discussion after the list (a sentence starting with a capital), if any."""
    text = re.sub(r"^Syn\.?\s*[–-]*", "", text.strip())
    listed, *rest = re.split(r"\.\s+(?=[A-Z])", text, maxsplit=1)
    words = [_synonym(w) for w in re.split(r";|(?<!\d),|,(?!\d)", listed)]  # not the commas of numbers
    return [w for w in words if w], (rest[0] if rest else "")


def _synonym(word):
    word = re.sub(r"\s*\([^)]*\)$", "", word.strip(" .")).strip()  # a note at the end, as in "tonic (vs. atonic)"
    word = re.sub(r"^(?:to|see)\s+", "", word, flags=re.IGNORECASE)  # infinitive of a verb, or "See" of a reference
    return "" if word in ("", "etc") else word


def _key(text):
    return tidy(re.sub(r"[*\"`]", "", text))


def _unique(items):
    return list(dict.fromkeys(k for k in items if k))


def _entity(name):
    if name in ENTITIES:
        return ENTITIES[name]
    m = re.fullmatch(r"frac(\d+)(?:x(\d+))?", name)
    if not m:
        return ""
    if m.group(2):
        return f"{m.group(1)}/{m.group(2)}"
    return f"{m.group(1)[:1]}/{m.group(1)[1:]}"


def _parse(text):
    """The tags and text of an entry. A paragraph break closes the tags that are open, except those in CARRY."""
    root = Node("p")
    stack = [root]
    for m in TOKEN.finditer(text):
        name = m.group(2)
        if name:
            if m.group(1):
                for k in range(len(stack) - 1, 0, -1):
                    if stack[k].name == name:
                        del stack[k:]
                        break
            elif name == "p":
                stack = [root] + [n for n in stack[1:] if n.name in CARRY]
            elif name not in VOID:
                node = Node(name)
                stack[-1].kids.append(node)
                stack.append(node)
        elif m.group(3):
            stack[-1].kids.append(_entity(m.group(3)))
        elif m.group(4):
            stack[-1].kids.append(ESCAPES.get(m.group(4), ""))
        elif m.group(5):
            continue
        else:
            stack[-1].kids.append(m.group(0))
    return root


def _flatten(kids, out=None):
    """The text and the atoms (ATOMS) of some tags, in order; the other tags are taken apart."""
    out = [] if out is None else out
    for kid in kids:
        if isinstance(kid, str):
            out.append(kid)
        elif kid.name in DROP:
            continue
        elif kid.name in ATOMS:
            out.append(kid)
        else:
            _flatten(kid.kids, out)
    return out


def _find(parent, names):
    """The tags called `names` inside `parent` (a node or a list of items), in document order."""
    found = []
    for kid in parent.kids if isinstance(parent, Node) else parent:
        if isinstance(kid, Node):
            if kid.name in names:
                found.append(kid)
            found.extend(_find(kid, names))
    return found


def _text(node, skip=()):
    """The text of a node, without the tags in `skip` and DROP, as one line."""
    parts = []
    _gather(node.kids if isinstance(node, Node) else node, skip, parts)
    return _clean("".join(parts))


def _gather(kids, skip, parts):
    for kid in kids:
        if isinstance(kid, str):
            parts.append(kid)
        elif kid.name == "grk":
            inner = []
            _gather(kid.kids, skip, inner)
            parts.append(_greek("".join(inner)))
        elif kid.name not in DROP and kid.name not in skip and kid.name not in NOT_TEXT:
            _gather(kid.kids, skip, parts)


def _greek(text):
    """Greek written in roman letters (webfont.txt): breathing before a letter, accents and marks after it."""
    return GREEK_LETTER.sub(_greek_letter, text)


def _greek_letter(m):
    base = m.group(2)
    char = GREEK.get(base.lower(), base)
    if base[0].isupper():
        char = char.upper()
    if char == "σ" and not m.string[m.end():m.end() + 1].isalpha():
        char = "ς"
    marks = "".join(GREEK_MARKS[c] for c in m.group(1) + m.group(3))
    return unicodedata.normalize("NFC", char + marks)


def _clean(text):
    text = re.sub(r"\[=\s*([^\]]*)\]", lambda m: f"({m.group(1)})" if len(m.group(1)) > 3 else "", text)
    text = re.sub(r"[{}_<>\\]", "", text)  # braces, underscores, stray angle brackets and backslashes
    text = re.sub(r"(?<=[A-Za-z])[*\"`](?=[A-Za-z])", "", text)  # syllable and accent marks of a headword
    text = tidy(text).replace("--", "–")
    return re.sub(r"[;,]\s*(?=[.;,])", "", text)  # a separator left by a removed label, as in "packing; , a"


def _plain(text):
    """The plain text of a string of the source, for the abbreviation file."""
    return _text(_parse(text))
