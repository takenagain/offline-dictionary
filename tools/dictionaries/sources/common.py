"""Helpers shared by the parsers in this folder."""
import re
import unicodedata

# Parts of speech as the plugin shows them. Transitive and intransitive are labels of a sense, not parts of speech.
PARTS_OF_SPEECH = {
    "noun", "plural noun", "proper noun", "verb", "adjective", "adverb", "pronoun", "preposition", "conjunction",
    "interjection", "determiner", "article", "numeral", "prefix", "suffix", "abbreviation", "participle", "phrase",
    "combining form", "auxiliary verb", "particle", "letter",
}


def tidy(text):
    """One line of plain text: composed Unicode, single spaces, no space before a closing mark."""
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()
    return re.sub(r" ([,;:.!?)\]])", r"\1", text)


def clip(text, limit):
    """`text` cut at a word boundary, with an ellipsis, when it is longer than `limit` characters."""
    text = tidy(text)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def unique(items):
    return list(dict.fromkeys(x for x in items if x))


def sense(definition, labels=(), examples=(), synonyms=(), antonyms=()):
    out = {"d": tidy(definition)}
    for key, items in (("t", labels), ("x", examples), ("y", synonyms), ("a", antonyms)):
        items = unique(tidy(x) for x in items)
        if items:
            out[key] = items
    return out


def entry(word, senses, pos="", pronunciation="", origin="", synonyms=(), antonyms=()):
    out = {"w": tidy(word)}
    for key, text in (("p", pos), ("i", pronunciation), ("o", origin)):
        text = tidy(text)
        if text:
            out[key] = text
    out["s"] = [s for s in senses if s["d"]]
    for key, items in (("y", synonyms), ("a", antonyms)):
        items = unique(tidy(x) for x in items)
        if items:
            out[key] = items
    return out
