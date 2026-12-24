"""Chambers's Twentieth Century Dictionary of the English Language (1908), edited by Thomas Davidson.

Source: Project Gutenberg ebooks 37683 (A-D), 38538 (E-M), 38699 (N-R) and 38700 (S-Z, with the appendices). The book
is from 1908 and in the public domain; the Project Gutenberg texts carry the Project Gutenberg License.
Path: the folder with pg37683.txt, pg38538.txt, pg38699.txt and pg38700.txt (UTF-8, CRLF line ends). The Gutenberg
header and licence, the front matter, the transcriber's notes and the illustrations are not read.
"""
import glob
import os
import re
import unicodedata

from .common import clip, entry, sense, tidy

# Capitals of the source (headwords are printed in capitals): Latin-1 and Latin Extended-A, lower-case letters left out.
_UPPER = "A-Z\u00c0-\u00d6\u00d8-\u00de" + "".join(
    re.escape(chr(c)) for c in range(0x100, 0x180) if chr(c).isupper())
_LOWER = "a-z\u00df-\u00f6\u00f8-\u00ff" + "".join(
    re.escape(chr(c)) for c in range(0x100, 0x180) if chr(c).islower())
_CAPWORD = rf"-?[{_UPPER}](?:[{_UPPER}'\u2019/]|-(?!-)|\.(?=[{_UPPER}\-]))*(?![{_LOWER}])"
_CAPITEM = rf"{_CAPWORD}(?: {_CAPWORD})*"
_CAP_START = rf"[{_UPPER}]"

# Transcription codes of the source: [=a] macron, [)a] breve, [.a] dot above. The mark goes on every letter of a code.
_MARKS = {"=": "\u0304", ")": "\u0306", ".": "\u0307"}
_CODE = re.compile(r"\[([=).])([A-Za-z]+)\]")

# Parts of speech as the source prints them in italics: (part of speech, label that the senses get).
_POS = {
    "n": ("noun", ""), "n.": ("noun", ""), "ns.": ("noun", ""), "n.sing.": ("noun", ""),
    "n.pl.": ("plural noun", ""), "ns.pl.": ("plural noun", ""), "pl.": ("plural noun", ""),
    "adj": ("adjective", ""), "adj.": ("adjective", ""), "adjs.": ("adjective", ""), "p.adj.": ("adjective", ""),
    "p.adjs.": ("adjective", ""), "superl.": ("adjective", ""), "comp.": ("adjective", ""),
    "adv.": ("adverb", ""), "advs.": ("adverb", ""),
    "v.t.": ("verb", "transitive"), "vs.t.": ("verb", "transitive"), "v.i.": ("verb", "intransitive"),
    "vs.i.": ("verb", "intransitive"), "v.": ("verb", ""),
    "prep.": ("preposition", ""), "conj.": ("conjunction", ""), "interj.": ("interjection", ""),
    "pron.": ("pronoun", ""), "art.": ("article", ""), "num.": ("numeral", ""), "pfx.": ("prefix", ""),
    "suff.": ("suffix", ""), "abbrev.": ("abbreviation", ""), "pa.p.": ("participle", ""),
    "pr.p.": ("participle", ""), "pa.t.": ("verb", ""),
}

# Words that lead a derived word without a definition (a form of the entry), and the note on a language.
_FORM_LEADERS = ("Also ", "also ", "Dims. ", "Dim. ", "Fem. ", "Masc. ", "Pl. ")
_FORM_WORD = re.compile(rf"^[{_LOWER}'\-]+$")
_NOT_FORMS = {"as", "that", "which", "who", "in", "of", "the", "to", "a", "an", "with", "by", "for", "on", "at"}
_ITALIC_FORMS = {"fem.", "masc.", "dim."}  # italic words that lead a form
_FORM_MARKERS = {"pl.", "n.pl.", "pr.p.", "pa.p.", "pa.t.", "n.sing."}
_NOTE_LEADERS = ("Fr.", "It.", "Ger.", "L.", "Gr.", "Sp.", "Dut.", "A.S.", "Heb.", "Ar.", "Ir.", "Scand.", "Sans.")

# Labels: the source's abbreviations written out. Proper names keep their capital. Languages come from the same list.
_LABELS = {
    "aor.": "aorist", "abbrev.": "abbreviation", "abl.": "ablative", "accus.": "accusative", "agri.": "agriculture",
    "alg.": "algebra", "anat.": "anatomy", "app.": "apparently", "arch.": "archaic", "archit.": "architecture",
    "arith.": "arithmetic", "astrol.": "astrology", "astron.": "astronomy", "attrib.": "attributive",
    "B.": "Bible", "biol.": "biology", "book-k.": "book-keeping", "bot.": "botany", "carp.": "carpentry",
    "chem.": "chemistry", "coll.": "colloquial", "colloq.": "colloquial", "conch.": "conchology",
    "cook.": "cookery", "crystal.": "crystallography", "dat.": "dative", "demons.": "demonstrative",
    "dial.": "dialect", "Dict.": "dictionary", "dim.": "diminutive", "dub.": "doubtful",
    "eccles.": "ecclesiastical history", "elect.": "electricity", "entom.": "entomology", "esp.": "especially",
    "fem.": "feminine", "fig.": "figurative", "fort.": "fortification", "freq.": "frequentative",
    "gen.": "genitive", "gener.": "general", "geog.": "geography", "geol.": "geology", "geom.": "geometry",
    "gram.": "grammar", "gun.": "gunnery", "her.": "heraldry", "hist.": "history", "hort.": "horticulture",
    "hum.": "humorous", "imit.": "imitative", "imper.": "imperative", "inten.": "intensive",
    "interrog.": "interrogative", "jew.": "jewellery", "law": "law", "lit.": "literally", "mach.": "machinery",
    "masc.": "masculine", "math.": "mathematics", "mech.": "mechanics", "med.": "medicine",
    "metaph.": "metaphysics", "Milt.": "Milton", "mil.": "military", "min.": "mineralogy", "mod.": "modern",
    "mus.": "music", "myth.": "mythology", "nat. hist.": "natural history", "naut.": "nautical",
    "neg.": "negative", "neut.": "neuter", "N.T.": "New Testament", "obs.": "obsolete", "opt.": "optics",
    "orig.": "originally", "ornith.": "ornithology", "O.T.": "Old Testament", "paint.": "painting",
    "paleog.": "paleography", "paleon.": "paleontology", "palm.": "palmistry", "path.": "pathology",
    "pass.": "passive", "perf.": "perfect", "phil.": "philosophy", "philol.": "philology", "phon.": "phonetics",
    "phot.": "photography", "phrenol.": "phrenology", "phys.": "physics", "physiol.": "physiology",
    "poet.": "poetical", "pol. econ.": "political economy", "poss.": "possessive", "print.": "printing",
    "pros.": "prosody", "prov.": "provincial", "R.C.": "Roman Catholic", "rare": "rare", "rhet.": "rhetoric",
    "Scot.": "Scottish", "Scots law": "Scots law", "sculp.": "sculpture", "Shak.": "Shakespeare",
    "slang": "slang", "Spens.": "Spenser", "subj.": "subjunctive", "superl.": "superlative",
    "surg.": "surgery", "Tenn.": "Tennyson", "teleg.": "telegraphy", "theat.": "theatre", "theol.": "theology",
    "trig.": "trigonometry", "U.S.": "American", "vul.": "vulgar", "zool.": "zoology", "Amer.": "American",
    "Eng.": "English", "Pr.Bk.": "Book of Common Prayer", "Mt.": "mount", "Prof.": "professor",
    "part.": "participle", "ger.": "gerundive", "prob.": "probably", "perh.": "perhaps", "fut.": "future",
    "pres.": "present", "indic.": "indicative", "infin.": "infinitive", "transitive": "transitive",
    "intransitive": "intransitive",
    # Languages, as a note before a definition.
    "L.": "Latin", "Gr.": "Greek", "Fr.": "French", "Ger.": "German", "It.": "Italian", "Ital.": "Italian",
    "Sp.": "Spanish", "Dut.": "Dutch", "A.S.": "Anglo-Saxon", "Heb.": "Hebrew", "Ar.": "Arabic", "Ir.": "Irish",
    "Gael.": "Gaelic", "Scand.": "Scandinavian", "Sans.": "Sanskrit", "Pers.": "Persian", "Turk.": "Turkish",
    "Port.": "Portuguese", "Ice.": "Icelandic", "Sw.": "Swedish", "Dan.": "Danish", "Hind.": "Hindustani",
    "Chin.": "Chinese", "Jap.": "Japanese", "Russ.": "Russian", "Pol.": "Polish", "Norw.": "Norwegian",
    "Teut.": "Teutonic", "Celt.": "Celtic", "Goth.": "Gothic", "Prov.": "Provençal", "Bav.": "Bavarian",
    "Bohem.": "Bohemian", "Braz.": "Brazilian", "Bret.": "Breton", "Carib.": "Caribbean", "Chal.": "Chaldean",
    "Corn.": "Cornish", "Egypt.": "Egyptian", "Finn.": "Finnish", "Flem.": "Flemish", "Fris.": "Frisian",
    "Hung.": "Hungarian", "Ind.": "Indian", "Ion.": "Ionic", "Jav.": "Javanese", "Lith.": "Lithuanian",
    "L. L.": "Low Latin", "M. E.": "Middle English", "Mex.": "Mexican", "Norm.": "Norman",
    "O. Fr.": "Old French", "Peruv.": "Peruvian", "Singh.": "Singhalese", "Slav.": "Slavonic",
    "Austr.": "Australian", "Beng.": "Bengali", "Rom.": "Romance", "R.C. Church": "Roman Catholic Church",
    "Late L.": "Late Latin", "Gr. Church": "Greek Church", "Eng. law": "English law", "U.S. slang": "American slang",
    "Scand. myth.": "Scandinavian mythology", "or Her.": "or heraldry", "W.": "Welsh", "pl.": "plural",
    "electr.": "electricity", "logic": "logic", "golf": "golf", "cricket": "cricket", "billiards": "billiards",
    "fencing": "fencing", "mining": "mining", "art": "art", "physics": "physics",
}

# A respelling may have italic letters (awl-too-ge_th_'er), commas (curvilinear, kur-vi-lin'i-ar, CURVILINEAL) and a
# note in brackets (rich (_comp._ RICH'ER, _superl._ RICH'EST)).
_RESPELL_POS = re.compile(r"^,\s*(?:((?:[^_\[\].:;()]|_[^_]+_|\([^()]*\))*?)\s*,\s*)?_([^_]+)_")
_RESPELL_PLAIN = re.compile(r"^,\s*([^\s,()_.:;]+)\s*(?=[(.:;,]|$)")
_EQUALS_DEF = re.compile(r"^,?\s*_([^_]+)_=(.+)$", re.S)
_EQUALS_ALIAS = re.compile(r"^=\s*_?([^\s_.()]+)_?(?:\s*\(q\.v\.\))?\.?\s*$")
_TARGET = rf"_?({_CAPITEM}|[A-Za-z\u00c0-\u024f][A-Za-z\u00c0-\u024f'\-]*)_?"
_ALIAS = re.compile(rf"^\.?\s*(?:[Ss]ame as|See|see)\s+{_TARGET}")
_SAME_AS = re.compile(rf"[Ss]ame as\s+{_TARGET}")
_SEE_PAGE = re.compile(r"^\.?\s*See page\b")
_CAPS_REF = re.compile(rf"(?<![\w'.])([{_UPPER}][{_UPPER}'\u2019\-]*)(?!\w|'|\.[A-Za-z])")


_SPECIAL = {"['æ]": "\u01e3", "['Æ]": "\u01e2", "['y]": "\u0233"}  # æ and y with a macron


def transcribe(text):
    """The source's transcription codes ([=a], [)e], [.e], ['æ]) as letters with combining marks, in NFC."""
    def mark(m):
        return "".join(ch + _MARKS[m.group(1)] for ch in m.group(2))
    text = re.sub(r"\['[æÆy]\]", lambda m: _SPECIAL[m.group(0)], text)
    return unicodedata.normalize("NFC", _CODE.sub(mark, text))


_STRESS = re.compile(r"['\u2019](?![sS]\b)")  # an apostrophe that is not the possessive 's (ONE'S, SER'PENT'S-TONGUE)


def unstress(text):
    """The text with its accent marks removed: the possessive 's stays."""
    return _STRESS.sub("", text)


def fold(text):
    """A headword as a key: accent marks removed, lower case."""
    return tidy(unstress(text)).lower()


def _top_level(text, sep):
    """Positions where `sep` occurs outside brackets. Parentheses count too for a colon: the source leaves some open."""
    opening, closing = ("[(", "])") if sep == ":" else ("[", "]")
    depth = 0
    for i, c in enumerate(text):
        if c in opening:
            depth += 1
        elif c in closing:
            depth = max(0, depth - 1)
        elif depth == 0 and text.startswith(sep, i) and not text.startswith(":'", i):
            yield i


def _split_top(text, sep):
    parts, last = [], 0
    for i in _top_level(text, sep):
        if i >= last:
            parts.append(text[last:i])
            last = i + len(sep)
    parts.append(text[last:])
    return parts


def _label(content):
    """The written-out label for the source's abbreviations in `content`, or None when it is not a label."""
    content = content.replace("_", "").strip()
    if content in _LABELS:
        return _LABELS[content]
    parts = [p.strip() for p in re.split(r",\s*|\s+and\s+|;\s*", content)]
    if len(parts) > 1 and all(p in _LABELS for p in parts):
        return "; ".join(_LABELS[p] for p in parts)
    return None


def _leading_labels(text):
    """The labels in brackets that start `text`, and the text after them."""
    labels = []
    while True:
        m = re.match(r"\s*\(([^()]*)\)", text)
        if not m or _label(m.group(1)) is None:
            return labels, text
        labels.append(_label(m.group(1)))
        text = text[m.end():]


def _lower_ref(m):
    """A capitalised reference inside a definition, as a lower-case word (apostrophes removed)."""
    word = m.group(1)
    if len(re.sub(r"[^A-Za-z\u00c0-\u024f]", "", word)) < 2:
        return word
    return unstress(word).lower()


def _clean(text):
    """Plain text of a definition: no marks, references in lower case, written-out labels, one line."""
    text = re.sub(r"\(([^()]*)\)", lambda m: f"({_label(m.group(1))})" if _label(m.group(1)) else m.group(0), text)
    text = re.sub(r"\^\{([^{}]*)\}", r"^\1", text)
    text = text.replace("(})", "(curly bracket)").replace("<", ",")
    text = re.sub(r"\*(?=\s*[A-Z])", "", text).replace("*", "asterisk")
    text = text.replace("_", "").replace("[", "(").replace("]", ")").replace("(q.v.)", "(see that entry)")
    text = re.sub(r"(?<=[a-zāēīōūǣȳ])'(?=[a-zāēīōūǣȳ])(?!s\b)", "", text)
    text = _CAPS_REF.sub(_lower_ref, text)
    text = text.replace("--", "\u2013").replace("&c.", "etc.")
    return tidy(text).strip(" ,;.\u2013")


_QUOTE = re.compile(r"(?<![A-Za-z])'([^']{10,300}?[.!?])'(?![A-Za-z])")


def _examples(part):
    """The quoted sentences of a sense (at most two) and the sense without them. A quote is a sentence of three
    words or more."""
    found = []
    for m in _QUOTE.finditer(part):
        if len(m.group(1).replace("_", "").split()) >= 3 and len(found) < 2:
            found.append(m)
    examples = [clip(tidy(m.group(1).replace("_", "").replace("--", "\u2013")), 250) for m in found]
    for m in reversed(found):
        part = part[:m.start()] + part[m.end():]
    return examples, part


def _senses(text, labels=()):
    """The senses of a text: each part between colons is one sense, with the labels it starts with."""
    out, pending = [], []
    for part in _split_top(text, ":"):
        found, part = _leading_labels(part.strip())
        examples, part = _examples(part)
        if examples:
            trailing = re.search(r"\(([^()]*)\)\s*$", part)
            if trailing and _label(trailing.group(1)) is not None:
                found.append(_label(trailing.group(1)))
                part = part[:trailing.start()]
        d = _clean(part)
        if not d:
            pending.extend(found)
            continue
        out.append(sense(clip(d, 1500), labels=pending + found + list(labels), examples=examples))
        pending = []
    return out


def _origin(text):
    """The etymology in the last square brackets of `text`, and the text without it."""
    m = re.search(r"\[([^\[\]]*)\]\s*$", text)
    if not m:
        return "", text
    origin = tidy(_CAPS_REF.sub(_lower_ref, m.group(1).replace("_", "").replace("--", " from ")))
    return clip(origin, 500), text[:m.start()]


def _is_structural(after, in_parentheses):
    """Whether the text after a double dash starts a part of speech, a derived word or a form, not a dash.
    Inside a parenthesis only a part of speech counts: the source leaves some parentheses open."""
    s = after.lstrip()
    if re.match(r"[a-z]+\.?:\s", s) and s.split(":")[0].rstrip(".") in _POS:
        return True
    if _plain_pos(s):  # a part of speech in plain type, as in '--v.t to roll'
        return True
    m = re.match(r"_([^_]+)_", s)
    if m and (m.group(1) in _POS or m.group(1) in _ITALIC_FORMS):
        return True
    if in_parentheses:
        return False
    return s.startswith(_FORM_LEADERS + _NOTE_LEADERS) or bool(re.match(_CAP_START, s))


def _segments(body):
    """The body split at its structural double dashes. Double dashes inside brackets are not split."""
    cuts = [i for i in _top_level(body, "--")
            if _is_structural(body[i + 2:], body[:i].count("(") > body[:i].count(")"))]
    out, last = [], 0
    for i in cuts:
        out.append(body[last:i])
        last = i + 2
    out.append(body[last:])
    return out


def _plain_pos(text):
    """The part of speech that starts `text` in plain type, with a dot inside: 'v.t to roll' is 'v.t.', or None."""
    m = re.match(r"\s*([a-z]+(?:\.[a-z]+)+)\s+", text)
    for name in ((m.group(1), m.group(1) + ".") if m else ()):
        if name in _POS:
            return name
    return None


def _skip_second_pos(text):
    """The text after a second part of speech that follows the first one ("_adj._ and _n._"): the second is not used."""
    m = re.match(r"\s*and\s+_([^_]+)_\s*", text)
    return text[m.end():] if m and _pos_name(m.group(1)) in _POS else text


def _pos_name(italic):
    """The part of speech as the source prints it in italics: 'v.t..' (a typo) is 'v.t.'."""
    return italic.replace("..", ".")


def _take_pos(text):
    """The part of speech at the start of `text`: ((part of speech, label), rest), or (None, text)."""
    plain = re.match(r"\s*([a-z]+\.?):\s*", text)  # the source sometimes writes 'adj:' without italics
    if plain and plain.group(1) in _POS:
        return _POS[plain.group(1)], text[plain.end():]
    if (name := _plain_pos(text)):
        return _POS[name], text[re.match(r"\s*\S+\s+", text).end():]
    m = re.match(r"\s*_([^_]+)_\s*", text)
    if not m or _pos_name(m.group(1)) not in _POS:
        return None, text
    return _POS[_pos_name(m.group(1))], _skip_second_pos(text[m.end():])


def _items(text):
    """Capitalised items of a segment: (names, labels, definition or None), one for each item split by ';'."""
    for part in re.split(rf";\s+(?={_CAP_START})", text):
        part = part.strip()
        m = re.match(rf"({_CAPITEM}(?:(?:,\s+|\s+or\s+){_CAPITEM})*)", part)
        if not m:
            continue
        names = [x for x in re.split(r",\s+|\s+or\s+", m.group(1)) if x]
        rest = part[m.end():]
        labels = []
        while True:
            p = re.match(r"\s*\(([^()]*)\)", rest)
            if not p:
                break
            if _label(p.group(1)) is not None:
                labels.append(_label(p.group(1)))
            rest = rest[p.end():]
        rest = rest.strip()
        if re.match(r",\s+or\s", rest):  # an alternative of the phrase ("A LIGHT, or EMPTY, PURSE"): not a key
            continue
        yield names, labels, (rest[1:].strip() if rest.startswith(",") else None)


_SUFFIXES = {"al", "ic", "ical", "ing", "ed", "er", "ly", "ness", "ism", "ist", "ous", "ian", "ize", "ise"}


def _extend(base, item):
    """The word that a dashed name makes with the name before it. A suffix is added (AARONIC, -AL: aaronical); another
    word replaces the last part of a hyphenated name (SHOP'-BOY, -GIRL: shop-girl)."""
    if "-" in base and item not in _SUFFIXES:
        return base.rsplit("-", 1)[0] + "-" + item
    return base + item


def _expand(names):
    """Keys of a list of names, the dashed ones made with the name before them."""
    base, out = None, []
    for name in names:
        f = fold(name)
        if f.startswith("-") and base:
            out.append(_extend(base, f[1:]))
        else:
            if not f.startswith("-"):
                base = f
            out.append(f)
    return list(dict.fromkeys(k for k in out if k))


def _group(keys, senses=(), pos="", origin="", pronunciation=""):
    ent = entry(keys[0], senses, pos=pos, pronunciation=pronunciation, origin=origin) if senses else None
    return {"keys": keys, "entry": ent}


def _derived(seg, current, origin):
    """The groups that one structural segment after the main entry makes. `current` is the word that the senses of the
    segment belong to (the main entry, or the last derived word with a definition); `origin` is its own etymology."""
    pos_info, rest = _take_pos(seg.strip())
    pos, pos_labels = pos_info or ("", "")
    rest = rest.strip()
    if rest.startswith(_NOTE_LEADERS):
        return []
    also = rest.startswith("Also ")
    for leader in _FORM_LEADERS:
        if rest.startswith(leader):
            rest = rest[len(leader):].strip()
            break
    italic = re.match(r"_([^_]+)_\s*", rest)
    if italic and italic.group(1) in _ITALIC_FORMS:
        rest = rest[italic.end():]
    labels = [pos_labels] if pos_labels else []
    marker = re.match(r"\s*_([^_]+)_", seg)
    if marker and marker.group(1) in _FORM_MARKERS and not re.match(_CAP_START, rest):
        flat = re.sub(r"\b(?:pa\.t|pa\.p|pr\.p|n\.pl|pl)\.\s*", "", rest.replace("_", "")).strip()
        words = []
        for w in (x.strip(" .") for x in re.split(r"\s*[,;]\s*|\s+(?:and|or)\s+", flat)):
            if not _FORM_WORD.match(w) or w in _NOT_FORMS:
                break
            words.append(fold(w))
        return [{"keys": words, "entry": None, "forms": True}] if words else []
    if re.match(_CAP_START, rest):
        groups = []
        for names, found, definition in _items(rest):
            keys = _expand(names)
            if definition:
                phrase = " " in keys[0]
                senses = _senses(definition, labels + found)
                groups.append(_group(keys, senses, pos or ("phrase" if phrase else ""), origin))
            else:
                groups.append({"keys": keys, "entry": None, "forms": True})
        return groups
    if also:  # --Also _Marool_, _Bowstring-hemp_.: alternative words in italics
        words = [fold(w) for w in re.findall(r"_([^_]+)_", rest)]
        return [{"keys": words, "entry": None, "forms": True}] if words else []
    if pos and rest:
        return [_group(list(current), _senses(rest, labels), pos, origin)]
    return []


# A second headword with its own respelling, before the part of speech: GUARANTEE, gar-an-te', GUARANTY, gar'an-ti, _n._
_SECOND_HEAD = re.compile(rf"^(,\s*[^,_()]+),\s*({_CAPITEM}),\s*[^,_()]+(?=,\s*_)")
# A note in brackets after the headword, before the respelling: CAR (old form CARR), kär, _n._
_HEAD_NOTE = re.compile(r"^\s*\([^()]*\)(?=\s*,)")


def parse_paragraph(text):
    """The groups of one paragraph of the source. A group has `keys` and an `entry` (None for a form or an alias);
    an alias group has `alias`, the folded headword it refers to."""
    text = transcribe(text.replace("[Illustration]", ""))
    m = re.match(rf"{_CAPITEM}(?:(?:, | or | and )(?:{_CAPITEM}))*", text)
    if not m:
        return []
    head = m.group(0)
    rest = text[m.end():]
    if rest.startswith("!"):  # PANEM ET CIRCENSES! (L.), ...: the mark belongs to the headword
        rest = rest[1:]
    if (pair := _SECOND_HEAD.match(rest)):  # GUARANTEE, gar-an-te', GUARANTY, gar'an-ti, _n._: the second is a key
        head = head + ", " + pair.group(2)
        rest = pair.group(1) + rest[pair.end():]
    without_note = _HEAD_NOTE.sub("", rest, count=1)
    if (found := _RESPELL_POS.match(without_note)) and _pos_name(found.group(2)) in _POS:
        rest = without_note
    if "." in head and rest.startswith("."):
        head, rest = head + ".", rest[1:]
    head_keys = _expand([x for x in re.split(r", | or | and ", head) if x])
    pronunciation, pos, extra = "", None, []

    equals = _EQUALS_ALIAS.match(rest.strip()) if rest.lstrip().startswith("=") else None
    if equals:
        return [{"keys": head_keys, "entry": None, "alias": fold(equals.group(1))}]
    eq = _EQUALS_DEF.match(rest)
    if eq:
        extra.append(fold(eq.group(1)))
        rest = eq.group(2)
    else:
        respelled = _RESPELL_POS.match(rest)
        plain = _RESPELL_PLAIN.match(rest)
        if respelled and _pos_name(respelled.group(2)) in _POS:
            pronunciation = tidy(re.sub(r"\([^()]*\)", "", respelled.group(1) or "").replace("_", ""))
            pos, rest = _POS[_pos_name(respelled.group(2))], _skip_second_pos(rest[respelled.end():])
        elif plain:
            pronunciation, rest = plain.group(1), rest[plain.end():]
            pos, rest = _take_pos(rest)
        else:
            pos, rest = _take_pos(rest.lstrip(" ,"))
    if pos is None and " " in head_keys[0]:
        pos = ("phrase", "")
    if pos is None and head_keys[0].endswith("-"):
        pos = ("prefix", "")
    if pos is None and head_keys[0].startswith("-"):
        pos = ("suffix", "")
    pos_name, pos_labels = pos or ("", "")
    rest = rest.lstrip(" ,=")

    segs = _segments(rest)
    parts = [_origin(seg.strip()) for seg in segs]
    main_origin, main_text = parts[0][0] or parts[-1][0], parts[0][1]
    if _SEE_PAGE.match(main_text.strip()):
        return []
    alias = _ALIAS.match(_leading_labels(main_text.strip())[1].strip())
    if not alias and (same := _SAME_AS.search(main_text)) and len(main_text[:same.start()].strip(" .,")) <= 40:
        alias = same
    if alias:
        groups = [{"keys": head_keys + extra, "entry": None, "alias": fold(alias.group(1))}]
    else:
        senses = _senses(main_text, [pos_labels] if pos_labels else [])
        groups = [_group(head_keys + extra, senses, pos_name, main_origin, pronunciation)]
    forms, current = [], head_keys
    for i in range(1, len(segs)):
        own = parts[i][0] if i < len(segs) - 1 else ""
        found = _derived(parts[i][1], current, own)
        for g in found:
            if g.get("forms"):
                forms.extend(g["keys"])
            else:
                groups.append(g)
        current = next((g["keys"] for g in reversed(found) if g["entry"] is not None), current)
    groups[0]["keys"] += [k for k in forms if k not in groups[0]["keys"]]
    return groups


def _paragraphs(text):
    """Paragraphs of one Gutenberg file: blank lines separate them, line ends join with a space (or none after '-')."""
    text = text.replace("\r\n", "\n")
    start, end = text.find("*** START OF"), text.find("*** END OF")
    body = text[start:end] if start >= 0 else text
    for block in re.split(r"\n\s*\n", body):
        out = ""
        for line in (ln.strip() for ln in block.split("\n")):
            if line:
                out = line if not out else out + (line if out.endswith("-") else " " + line)
        if out:
            yield out


def _body(text):
    """The paragraphs after the title of the dictionary, which ends the front matter."""
    paras = list(_paragraphs(text))
    for i, p in enumerate(paras):
        if tidy(p) == "CHAMBERS'S TWENTIETH CENTURY DICTIONARY.":
            return paras[i + 1:]
    return paras


def _joined(paragraphs):
    """Paragraphs without illustrations, with a bracket that a page break split joined to the next paragraph."""
    buf = None
    for p in paragraphs:
        if p == "[Illustration]":
            continue
        if buf is not None and buf.count("[") > buf.count("]"):
            buf += " " + p
            continue
        if buf is not None:
            yield buf
        buf = p
    if buf is not None:
        yield buf


def records_from_paragraphs(paragraphs):
    """(keys, entry) for the paragraphs of the dictionary: references are merged into the keys of their targets."""
    groups = []
    for p in _joined(paragraphs):
        groups.extend(parse_paragraph(p))
    index = {}
    for g in groups:
        if g["entry"] is not None:
            index.setdefault(g["keys"][0], g)
    for g in groups:
        if "alias" in g and g["alias"] in index:
            target = index[g["alias"]]
            target["keys"] += [k for k in g["keys"] if k not in target["keys"]]
    for g in groups:
        if g["entry"] is not None and g["entry"]["s"] and all(g["keys"]):
            yield g["keys"], g["entry"]


def records(path):
    """(keys, entry) for every entry of the dictionary, read from the folder `path`."""
    def paragraphs():
        for name in sorted(glob.glob(os.path.join(path, "pg*.txt"))):
            with open(name, encoding="utf-8") as f:
                yield from _body(f.read())
    return records_from_paragraphs(paragraphs())
