"""The Concise Oxford Dictionary of Current English, by H. W. Fowler and F. G. Fowler.

Oxford, Clarendon Press, 1911 (impression of 1919). Out of copyright. Scan: https://archive.org/details/con00ciseoxforddicfowlrich

    records(folder) -> iterator of (keys, entry)

The folder holds the two readings of the scan and a list of words, see scan.py. The book writes everything as short as it can,
which is hard to read today and on a small screen, so the parser

- writes out the abbreviations that the book lists, and the initial that stands for the headword ("p. post" in PARCEL),
- gives every sense its own line and turns "(Naut.)" and the like into labels,
- collects the derived words ("Hence parcelling n.") in a last line and makes them keys as well.

Bold type is where the readings fail most, so a headword has to be a known word at its place in the alphabet. One that is not
gets the most similar known word between its neighbours. Headwords that cannot be settled are left out with their text.
"""
import bisect
import collections
import os
import re

from . import scan
from .common import entry, sense, unique

ADDENDA = 1062  # the first page with additions, which have an alphabet of their own

Raw = collections.namedtuple("Raw", "page forms classes body")

# Parts of speech. "v.t." and "v.i." also say something about the object.
CLASSES = {"n": "noun", "nn": "noun", "n pl": "plural noun", "a": "adjective", "aa": "adjective", "adj": "adjective",
           "adjj": "adjective", "adv": "adverb", "advv": "adverb", "pron": "pronoun", "prep": "preposition", "conj": "conjunction",
           "int": "interjection", "pref": "prefix", "preff": "prefix", "suf": "suffix", "suff": "suffix", "p p": "participle", "part": "participle",
           "v": "verb", "vb": "verb", "vv": "verb", "v t": "verb", "v i": "verb", "vv t": "verb", "vv i": "verb",
           "v aux": "auxiliary verb"}
CLASSES.update({"particle": "particle", "r aux": "auxiliary verb", "r t": "verb", "r i": "verb", "v l": "verb", "v": "verb", "vi": "verb", "vt": "verb"})  # misread ones
OBJECT = {"r t": "transitive", "vt": "transitive", "r i": "intransitive", "v l": "intransitive", "vi": "intransitive", "v t": "transitive", "vv t": "transitive", "v i": "intransitive", "vv i": "intransitive"}
CLASS = (r"(?:[vV]+\. ?(?:t|i|l|aux)|V\. ?[TI]|r\. ?(?:[ti]|aux)(?=\.)|v[it](?=\.)|particle(?=\s|$)|p\. ?p|n\. ?pl|nn?|aa?|adjj?|advv?|pron|prep|conj|int|preff?|suff?|vb|vv?|part)"
         r"(?:[.,:)](?![\w'])|(?= [&(A-Z])|(?<=particle)(?=\s|$))")
CLASS_LIST = re.compile(rf"(?<![\w'\"])(?:attrib\. |pred\. |rel\. |poss\. |(?:[123](?:st|nd|rd) )?pers\. |vbl |quasi-)?{CLASS}(?:(?:\s?(?:,|&|or)\s?|\s)+(?:{CLASS}|[ti]\.))*")
MORE_CLASSES = re.compile(rf"[\s,]*(?:(?:[&«¿]|\bor\b)\s?(?:{CLASS}|[ti]\.)[\s,]*)+")  # after a class list that broke off
# What the readings make of the part of speech right behind the first words
MISREAD_CLASS = re.compile(r"""(?P<head>[^\s,;:.()\[^!]+(?:\ [^\s,;:.()\[^!]+){0,2}(?:,?\ ?\([^)]*\))?)
    (?:[,;:]\s?|(?=[\^!]))(?:(?P<n>[\^!-]?n["'*]?|[IVHNil1!ıru»\]]{1,3}|ni|i?\\+|п|h|ad)|(?P<vt>[yr]\.\ ?t)|(?P<vi>[yr]\.\ ?i|v\.\ ?[1l!])|(?P<a>d)|(?P<aa>da)
    )[.,:;)-]{0,2}['*]?\s(?=[A-Z(\[=&])""", re.X)
RIGHT_CLASS = {"n": "n.", "vt": "v.t.", "vi": "v.i.", "a": "a.", "aa": "aa."}
PART_OF_A_WORD = re.compile(r"(?P<head>[^\s,;:.]+-(?:\d| ?\([^)]*\))?(?:, [^\s,;:.]+-)?),? ?"
                            r"(?:(?=(?:in )?com[bp]\b|repr\.|prefix|stem of)|comb[.,] forms?(?= ))")
OTHER_CLASS = re.compile(r"(?P<head>[^\s,;:.()]+(?: [^\s,;:.()]+){0,3}(?: \([^)]*\))?), (?P<class>phr\.|letter(?= \())")
OTHER_CLASSES = {"comb": "combining form", "phr.": "phrase", "letter": "letter"}

# Abbreviations of the book, for definitions and labels. A second form with a capital follows from the first.
WORDS = {
    "abbr": "abbreviation", "abs": "absolute", "acc": "according", "adj": "adjective", "adjj": "adjectives", "adv": "adverb",
    "advv": "adverbs", "allus": "allusive", "anc": "ancient", "arch": "architecture", "attrib": "attributive", "bibl": "biblical",
    "cogn": "cognate", "collect": "collective", "colloq": "colloquial", "comb": "combination", "compar": "comparative",
    "conj": "conjunction", "contempt": "contemptuous", "corresp": "corresponding", "correl": "correlative", "dial": "dialectal",
    "dim": "diminutive", "eccl": "ecclesiastical", "ellipt": "elliptical", "erron": "erroneously", "esp": "especially",
    "etym": "etymology", "euphem": "euphemistic", "exc": "except", "excl": "exclamation", "expr": "expressing",
    "facet": "facetious", "fem": "feminine", "fig": "figurative", "foll": "following word", "freq": "frequent",
    "gen": "general", "gram": "grammar", "hist": "history", "imit": "imitative", "imperat": "imperative", "impers": "impersonal",
    "ind": "indicative", "indef": "indefinite", "inf": "infinitive", "int": "interjection", "interrog": "interrogative",
    "intr": "intransitive", "iron": "ironical", "irreg": "irregular", "joc": "jocular", "lit": "literal", "masc": "masculine",
    "med": "medicine", "metaph": "metaphor", "mod": "modern", "neg": "negative", "obj": "object", "obs": "obsolete",
    "occas": "occasionally", "opp": "as opposed to", "orig": "originally", "part": "participle", "pass": "passive",
    "perh": "perhaps", "pers": "personal", "phr": "phrase", "phrr": "phrases", "pl": "plural", "poet": "poetic", "pop": "popularly",
    "poss": "possessive", "prec": "preceding word", "pred": "predicative", "pref": "prefix", "prep": "preposition",
    "prepp": "prepositions", "pres": "present", "prob": "probably", "pron": "pronoun", "pronn": "pronouns",
    "prov": "proverb", "ref": "reference", "refl": "reflexive", "rel": "relative", "repr": "representing", "rhet": "rhetorical",
    "sent": "sentence", "sing": "singular", "somet": "sometimes", "subj": "subject", "suf": "suffix", "superl": "superlative",
    "trans": "transitive", "transf": "in transferred sense", "translit": "transliteration", "usu": "usually", "var": "variant",
    "vb": "verb", "vbl": "verbal", "vbs": "verbs", "voc": "vocative", "vulg": "vulgar", "constr": "construction",
    "condit": "conditional", "contr": "contracted", "equiv": "equivalent", "w": "with", "wd": "word", "wds": "words",
    "p.p": "past participle", "v.t": "transitive verb", "v.i": "intransitive verb", "sc": "namely", "cf": "compare",
    "n": "noun", "nn": "nouns", "a": "adjective", "aa": "adjectives",
}
# Subjects and usage, as labels
LABELS = {
    **{k: WORDS[k] for k in ("abs", "attrib", "bibl", "collect", "colloq", "contempt", "dial", "eccl", "ellipt", "esp", "euphem",
                             "facet", "fig", "gram", "hist", "intr", "iron", "joc", "lit", "obs", "orig", "pl", "poet", "pop",
                             "pred", "refl", "rhet", "sing", "trans", "transf", "usu", "vulg", "pass", "impers", "imperat", "med",
                             "mod", "arch", "p.p", "allus", "prov", "abbr")},
    "alch": "alchemy", "alg": "algebra", "anat": "anatomy", "anglo-ind": "Anglo-Indian", "ant": "antiquities",
    "antiq": "antiquities", "archaeol": "archaeology", "astr": "astronomy", "astrol": "astrology", "astron": "astronomy",
    "austral": "Australian", "bacteriol": "bacteriology", "biol": "biology", "book-keep": "book-keeping", "bot": "botany",
    "camb": "Cambridge", "carp": "carpentry", "chem": "chemistry", "chron": "chronology", "class": "classical",
    "commerc": "commerce", "conch": "conchology", "crick": "cricket", "crystal": "crystallography", "dipl": "diplomacy",
    "dynam": "dynamics", "electr": "electricity", "engin": "engineering", "engl": "English", "eng": "English",
    "entom": "entomology", "eth": "ethics", "eton": "Eton", "fenc": "fencing", "fortif": "fortification", "geog": "geography",
    "geol": "geology", "geom": "geometry", "gk": "Greek", "herald": "heraldry", "hort": "horticulture", "hunt": "hunting",
    "ichth": "ichthyology", "ind": "Indian", "ir": "Irish", "jew": "Jewish", "log": "logic", "math": "mathematics",
    "mech": "mechanics", "metall": "metallurgy", "metaph": "metaphysics", "meteor": "meteorology", "mil": "military",
    "min": "mineralogy", "mining": "mining", "mus": "music", "myth": "mythology", "nat": "natural", "nav": "navy",
    "naut": "nautical", "opt": "optics", "ornith": "ornithology", "oxf": "Oxford", "paint": "painting", "parl": "parliament",
    "path": "pathology", "philol": "philology", "philos": "philosophy", "phon": "phonetics", "photog": "photography",
    "phys": "physics", "physiol": "physiology", "pol": "politics", "polit": "political", "econ": "economy", "print": "printing",
    "pros": "prosody", "psych": "psychology", "psychol": "psychology", "r.-c": "Roman Catholic", "rom": "Roman",
    "sc": "Scottish", "sculp": "sculpture", "statist": "statistics", "surg": "surgery", "surv": "surveying",
    "theatr": "theatre", "theol": "theology", "trig": "trigonometry", "typ": "typography", "univ": "university",
    "zool": "zoology", "zoogeog": "zoogeography", "u.s": "U.S.", "u.s.a": "U.S.", "st": "Stock", "exch": "Exchange",
    "dyn": "dynamics", "mineral": "mineralogy", "prosody": "prosody", "flg": "figurative", "s afr": "South African",
    "s amer": "South American", "n amer": "North American", "pol econ": "political economy", "n z": "New Zealand", "nat hist": "natural history",
}
LABELS.update({name.lower(): name for name in (
    "South African", "South American", "North American", "American", "African", "Australian", "East Indian", "West Indian", "Indian", "Anglo-Indian",
    "Anglo-Irish", "Roman Catholic", "Roman Catholic Church", "Church of England", "university", "universities")})
LINK_WORDS = set("now also chiefly only mostly often formerly as & or in and of especially usually".split())
LABEL_WORDS = set("""archaic slang law logic rare comic cricket
football golf billiards cards whist chess croquet rowing tennis hockey shooting hunting fishing racing sport turf school army
navy business journalism mining nautical childish humorous proverbial somewhat fencing boxing wrestling skating dancing
gambling history music art stage nursery""".split())
CLASS_LABELS = {"n": "noun", "nn": "noun", "vb": "verb", "v": "verb", "v.t": "transitive verb", "v.i": "intransitive verb",
                "v.t. & i": "verb", "v.i. & t": "verb", "adj": "adjective", "a": "adjective", "adv": "adverb", "prep": "preposition",
                "conj": "conjunction", "int": "interjection", "pron": "pronoun", "part": "participle", "n. pl": "plural noun"}

LANGUAGES = {
    "L": "Latin", "LL": "Late Latin", "F": "French", "OF": "Old French", "AF": "Anglo-French", "ONF": "Old Northern French",
    "Fr": "French", "E": "English", "ME": "Middle English", "OE": "Old English", "G": "German", "LG": "Low German",
    "MLG": "Middle Low German", "MHG": "Middle High German", "OHG": "Old High German", "HG": "High German", "Du": "Dutch",
    "MDu": "Middle Dutch", "Da": "Danish", "Sw": "Swedish", "Swed": "Swedish", "ON": "Old Norse", "Icel": "Icelandic",
    "Norw": "Norwegian", "It": "Italian", "Sp": "Spanish", "Port": "Portuguese", "Prov": "Provençal", "Rom": "Romance",
    "Teut": "Teutonic", "OTeut": "Old Teutonic", "WG": "West Germanic", "Goth": "Gothic", "Gk": "Greek", "Heb": "Hebrew",
    "Arab": "Arabic", "Aram": "Aramaic", "Pers": "Persian", "Skr": "Sanskrit", "Hind": "Hindustani", "Turk": "Turkish",
    "Russ": "Russian", "Pol": "Polish", "Boh": "Bohemian", "Bret": "Breton", "W": "Welsh", "Ir": "Irish", "Gael": "Gaelic",
    "Sc": "Scottish", "Slav": "Slavonic", "Corn": "Cornish", "Fris": "Frisian", "OFris": "Old Frisian", "OS": "Old Saxon",
    "Ass": "Assyrian", "Assyr": "Assyrian", "Malay": "Malay", "Austral": "Australian", "Amer": "American", "Afr": "African",
    "Ind": "Indian", "Chin": "Chinese", "Jap": "Japanese", "Com": "Common", "OSax": "Old Saxon", "EFris": "East Frisian", "OSp": "Old Spanish",
    "OPers": "Old Persian", "OCelt": "Old Celtic", "Celt": "Celtic", "MDa": "Middle Danish", "MSw": "Middle Swedish", "OSw": "Old Swedish",
    "OIr": "Old Irish", "ODu": "Old Dutch", "Scand": "Scandinavian", "Flem": "Flemish", "Mex": "Mexican", "Braz": "Brazilian",
    "Peruv": "Peruvian", "Egypt": "Egyptian", "Hung": "Hungarian", "Semit": "Semitic", "AL": "Anglo-Latin",
}
ORIGINS = {
    **WORDS, "f": "from", "cf": "compare", "dub": "dubious", "med": "medieval", "assim": "assimilated", "c": "century",
    "cc": "centuries", "conn": "connected", "corrupt": "corruption", "frequent": "frequentative", "intens": "intensive",
    "neut": "neuter", "nom": "nominative", "ult": "ultimately", "unkn": "unknown", "st": "stem", "thr": "through",
    "confus": "confusion", "infl": "influence", "transl": "translation", "attrib": "attributive", "anal": "analogy",
    "app": "apparently", "deriv": "derivative", "form": "formation", "invent": "invented", "mistransl": "mistranslation",
    "accus": "accusative", "genit": "genitive", "dat": "dative", "abl": "ablative", "instr": "instrumental", "term": "termination",
    "unexpl": "unexplained", "refash": "refashioned", "dissim": "dissimilated", "onomat": "onomatopoeic", "partic": "participial",
    "exx": "examples", "ex": "example", "ref": "reference", "hist": "history", "opp": "opposed to", "s": "singular",
    "a": "adjective", "n": "noun", "nn": "nouns", "v": "verb", "vv": "verbs", "acc": "accusative", "imit": "imitative",
    "redupl": "reduplicated", "assoc": "associated", "com": "common", "pronunc": "pronunciation", "lang": "language", "langg": "languages",
    "incept": "inceptive", "infin": "infinitive", "augment": "augmentative", "metath": "metathesis", "diff": "different", "spec": "specially",
    "comp": "compound", "prop": "properly", "improp": "improperly", "distrib": "distributive", "art": "article", "expl": "explained",
    "demonstr": "demonstrative", "interj": "interjection", "comparat": "comparative", "fam": "familiar", "perf": "perfect", "init": "initial",
}
# Single letters stand for the headword. What the readings make of them, alone and doubled (the plural).
COMPASS = {"N": "North", "S": "South", "E": "East", "W": "West"}
NAMES = {"Amer": "American", "Afr": "African", "Afric": "African", "Ind": "Indian", "Austral": "Australian", "Europ": "European", "Eur": "European",
         "Asiat": "Asiatic", "Ital": "Italian", "Engl": "English", "Brit": "British", "Ch": "Church", "Univ": "University", "Univv": "Universities"}
LANDS = "|".join(NAMES) + (r"|Americas?|Americans?|Africans?|Africa|India|Indies|Indians?|Asia|Asiatic|Australian?|Europe|Europeans?|Italy|Italian|Zealand\w*"
                           "|France|French|English|England|Eng|Anglia|German|Germans|Germany|Atlantic|Pacific|Russian?|Scotland|Britain|Spain"
                           "|Staffordshire|Switzerland|Carolina|Florida|Sea|Palestine|Croatian|Thessaly|London|End")
MISREAD_INITIALS = {"a": "d", "b": "6|o|O|&", "d": "a", "e": "c", "f": "J|I|t|/", "i": "/", "j": "/", "l": "I|1|Z|/", "m": "in|In|To|to", "p": "F|D", "q": "g|G|9",
                    "s": "8|&", "t": "1|£", "v": "r|R", "w": "xo|xv|Xv|iv|to|u|U"}
MISREAD_PLURALS = {"l": "Il|11|II|li", "q": "gq|99|9g|ga", "v": "vr"}
# Abbreviations that are misread again and again, everywhere and in origins
MISREAD = [(r"(?<![\w.-])[pP][iI]\.", "pl."), (r"(?<![\w.-])ng\.", "fig."), (r"\bad\)\.", "adj."), (r"\badr\.", "adv."), (r"\bcon\)\.", "conj."), (r"(?<![\w.-])ef\.", "cf.")]
LOST_STOP = re.compile(r"(?<![\w.'-])(esp|prec|usu|cogn|perh|etym|orig|foll|compds?|suf|adjj?|obs|prob|cf|phrr|colloq|ellipt|attrib|transf|abbr)"
                       r"(?=[\s,;:)\]]|$)")
MISREAD_ORIGIN = [
    (r"(?<![\w.-])(?:c[tilr]|et|e[tf])\.", "cf."), (r"\b(?:pr[ec]{2}|orec)\.", "prec."), (r"\b(?:to[il]l?|foil?)\.", "foll."),
    (r"\bdini?\.", "dim."), (r"\bfern\.", "fem."), (r"\bpern\.", "perh."), (r"\betyni\.", "etym."), (r"\bcog[ui]\.", "cogn."),
    (r"\bsut\.", "suf."), (r"\bret\.", "ref."), (r"\bvbf\.", "vb f."), (r"\bLas(?= (?:prec|foll))", "L as"), (r"\bcogn\. W\.", "cogn. w."),
    (r"\bLt\. ?(?=Gk)", "L f. "), (r"\b(L|F|OF|LL)(?=f\. )", r"\1 "), (r"\b(med|mod)\. ?(?=L\b)", r"\1. "),
    (r"(?<=\bf\. )(?:[I1l]|I[slIj]|Li|Ll|ls)(?= [^\W\d_]{2})", "L"), (r"(?<=\bf\. )Or(?= [^\W\d_]{2})", "OF"), (r"\bG[hlxi](?= )", "Gk"),
]
FOOTNOTE = re.compile(r"For (?:compounds|pronunciation|words|other words|adjj?\.?) .{0,75}?not given (?:see|consult) [A-Za-z]+[-.!•]*(?: ?[\d, ().]+)?"
                      r"(?:In words beginning with rh-? ?h is mute\.?)?"
                      r"|For (?:other )?(?:compounds|words|pronunciation(?: of words)?) (?:of|in) [a-z]{1,6}- ?(?:see|consult) [a-z]{1,6}-?[.,!•]*", re.I)
KEEP_CAPITALS = set("""U.S. AD BC MP TV ABC II III IV VI VII VIII IX XI XII XIII XIV XV XVI XVII XVIII XIX XX""".split())

STRESS = "'’‘`´•·*°^\""
ETC = re.compile(r"""(?<![\w&])(?:&\ ?[cсe]|[«‹¿>]\ ?[cсe]|(?<!-)[dkKxXtzNvuáàåäãâ38a4]c|d'c|á'c|&'c|8cc|Sec|&ç|«&?c|dce|Ac|Kc|&o)(?:\.(?!\w)|(?=[,;:)]))|(?<![\w&])de\.(?=[,;:)])""",
                 re.X)
SMALL = r"[^\W\d_]"
MARKED = rf"{SMALL}(?:{SMALL}|[{re.escape(STRESS)}-])*"


def letters(word):
    """Only the letters a to z of a word, which is also how the book sorts."""
    return re.sub(r"[^a-z]", "", scan.plain(word))


# --- One paragraph ----------------------------------------------------------------------------------------------------------


def clean(text):
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("—", " - ")
    text = LOST_STOP.sub(r"\1.", ETC.sub("etc.", FOOTNOTE.sub(" ", text)))
    text = re.sub(r"&(?=[^\W\d_]{2})", "& ", text)
    text = re.sub(r"\bmus\. (?=direction)", "musical ", re.sub(r"\bst\. (?=(?:& comb\. form )?of\b)", "stem ", text))
    text = re.sub(r"\b([Hh]ence|[Ww]hence)(?!for|so|ver)(?=[a-z(])", r"\1 ", text)
    for read, meant in MISREAD:
        text = re.sub(read, meant, text)
    text = re.sub(r"\betc\.[.,](?=[ )]) ?(?=\()", "etc. ", text)
    return re.sub(r"\s+", " ", text).strip(" |_~")


def class_names(text):
    """The parts of speech in a list such as "n., & v.t. & i." and whether the verb takes an object."""
    marks = [re.sub(r"[^a-z]+", " ", m.lower()).strip() for m in re.findall(CLASS + r"|(?<=& )[ti]\.", text)]
    marks = [{"t": "v t", "i": "v i"}.get(m, m) for m in marks]
    names = unique(CLASSES.get(m, "") for m in marks)
    objects = unique(OBJECT.get(m, "") for m in marks)
    return names, objects if names == ["verb"] and len(objects) == 1 else []


def _spellings(head):
    """The spelled forms before the part of speech, without pronunciations."""
    head = re.sub(r"\s[<«{‹]?-[^\s()]+\)", " ", head)  # "(-shl)" without its first bracket
    head = re.sub(r",? etc$", "", head).replace("--", "-")
    head = re.sub(rf"(?<=[{re.escape(STRESS)}])(?=\({SMALL}{{1,3}}\)\w)", "\0", head)  # "fe'(d)spar" keeps its letter
    head = re.sub(r"(?<=[^\w(\0])\([^)]*\)?|^\([^)]*\)", " ", head).replace("\0", "")  # "(-ej)" after a space; "wag(g)on" stays
    head = re.sub(r"(?<=\w)\((?:-[^)]*|[^)]*-|[^)]{3,})\)(?=[\s,]|$)", " ", head)  # "teach(tetsh)", "prevaricate(pri-)"
    forms = []
    for part in re.split(r"\s*(?:,|;| or )\s*", head):
        part = re.sub(rf"[^\w)?!]+$|^[^\w(-]+", "", part + ("-" if part.endswith("-") else "")) if not part.endswith("-") else part.strip(" .:")
        part = re.sub(r"\s*[\d½¼¾²³¹!?®]+(?: ?\(\d\))?$", "", part.strip())
        if re.search(SMALL, part):
            forms.append(part)
    return forms


def split_head(text):
    """Raw without a page, or None when the paragraph does not begin with a headword."""
    text = re.sub(r"^[^\w(\"'-]+", "", text)
    m = re.match(r"(?P<head>[^.;:\[]{1,45}?)[.,:]?\s+[Ss][ec][ec]\b\s*(?P<to>.*)", text)
    if m and not re.search(r"\s\w+\s\w+\s", m["head"]):
        return Raw(0, _spellings(m["head"]), [], ("See " + re.sub(r"\s?\d\.?$", "", m["to"])) if m["to"] else "")
    text = re.sub(r"^(-\w+\W{1,3})su[rtl]\.", r"\1suf.", text)
    text = re.sub(r"^(\S+, (?:conj|pron|prep|adv|int));(?= [(A-Z])", r"\1.", text)
    text = re.sub(r"^([^.\[]{2,50}, )(?:w\. ?(?=[ti]\.)|v\.(L)(?= &)|v\. ?(refl\.))",
                  lambda m: m[1] + ("v.i." if m[2] else "v. (refl.)" if m[3] else "v."), text)
    m = PART_OF_A_WORD.match(text)
    if m:
        return Raw(0, _spellings(m["head"]), ["comb"], text[m.end():])
    m = OTHER_CLASS.match(text)
    if m:
        return Raw(0, _spellings(m["head"]), [m["class"]], text[m.end():])
    m = MISREAD_CLASS.match(text)
    if m:
        text = f"{m['head']}, {RIGHT_CLASS[m.lastgroup]} {text[m.end():]}"
    best = CLASS_LIST.search(text, 1, 130)
    while best:
        before = text[:best.start()]
        if (re.search(r"[\s,.;:)]$", before) and before.rfind("(") <= before.rfind(")")
                and re.search(rf"{SMALL}{{2}}|^-?{SMALL}-?, $", before)):
            break
        best = CLASS_LIST.search(text, best.start() + 1, 130)  # "(-a), n.": the "a" was a sound
    if best:
        head, rest, more = text[:best.start()], text[best.end():], ""
        m = MORE_CLASSES.match(rest)
        if m:
            more, rest = " & " + re.sub(r"[«¿]", "&", m[0]), rest[m.end():]
        m = re.match(rf"(\s*\([^()]*\))\s?(,\s?&\s{CLASS})", rest)  # "v.i. & t. (sank, sunk), & n."
        if m:
            more, rest = more + m[2], m[1] + rest[m.end():]
        bare = re.sub(r"\s+(?=,)", "", re.sub(r"\([^)]*\)", "", head)).strip(" ,.;:")
        size = len(re.findall(r"[^\s,]+", bare))
        if size > 5 or re.search(r"[.;:] |^[A-Z]\S+ [^,(]+ ", bare):
            # The line of the headword came after another line: "Vaulted recess in room-wall, alcove, n. esp. for bed."
            lead = re.match(r"(?P<lead>.*[a-z)\]]{2}[,.;]?) (?P<head>[^\s,.;]+(?: \([^)]*\))?,? )$", head)
            if lead:
                head, rest = lead["head"], " " + lead["lead"] + rest
            elif size > 4 or re.search("[.;:] ", bare):  # and not a name such as "Damon & Pythias"
                return None
        forms = _spellings(head)
        if forms and not re.search(r"pref|suf", best.group(0)):
            forms[0] = forms[0].rstrip("-")
        return Raw(0, forms, [best.group(0) + more], rest)
    m = re.match(r"(?P<head>[^\s,;:.()]+(?:, -?[^\s,;:.()]+){0,2}?(?: \([^)]*\))?)[.,]? "
                 r"(?=(?:pl|obj|subj|poss|past|compar|superl|var|contr|abbr|abl|fam)\. |past (?:& p\.p\. )?of\b|form (?:of|taken)\b|short for\b|="
                 r"|contraction of\b|musical direction|(?:fe)?male name|name of\b)", text)
    if m:
        return Raw(0, _spellings(m["head"]), [], text[m.end():])
    m = re.match(r"(?P<head>[^\s,;:.()]+(?: [^\s,;:.()]+){0,2}(?: \([^)]*\))?)[.,] (?=[(A-Z=])", text)
    if m:
        return Raw(0, _spellings(m["head"]), [], text[m.end():])
    return None


# --- Headwords --------------------------------------------------------------------------------------------------------------

ALIKE = {frozenset(p) for p in ("rp", "ec", "eo", "oc", "lt", "il", "it", "ft", "nu", "ao", "ae", "hb", "vy", "ij", "gq", "li", "lf",
                                "un", "nh", "as", "gy", "mn", "ps", "kh", "vu", "od", "dt", "rt", "ri", "rf", "jy", "wv", "sr", "bp")}


def difference(a, b, limit):
    """Edit distance between two words in which letters that look alike cost little. "?" stands for any sign."""
    if abs(len(a) - len(b)) > limit + 1:
        return limit + 1
    row = [0.0]
    for c in b:
        row.append(row[-1] + (1 if len(row) > 1 else 0.5))  # the first letter is missed now and then
    for x in a:
        cut = 0.3 if x == "?" else 0.6 if x in "ilt" else 1.0
        new = [row[0] + cut]
        for j, y in enumerate(b, 1):
            swap = 0.0 if x == y else 0.3 if x == "?" else 0.15 if x == "p" and y == "r" else 0.35 if frozenset((x, y)) in ALIKE else 1.0
            new.append(min(row[j - 1] + swap, row[j] + cut, new[j - 1] + 1.0))
        row = new
        if min(row) > limit:
            return limit + 1
    return row[-1]


def _printed(word):
    """(form, cost) for the ways to read a word. The types for "fl", "fi" and "ff" look like an n or an h."""
    yield word, 0.0
    m = re.search("ff[il]|f[fil]", word)
    if m:
        for sign in "nh":
            yield word[:m.start()] + sign + word[m.end():], 0.5


class Vocabulary:
    """Known words by their letters. `headwords` are those that other dictionaries of the time explain."""

    def __init__(self, known, headwords=()):
        self.headwords = {letters(word) for word in headwords}
        self.spelled = collections.defaultdict(list)
        for word in known:
            self.spelled[letters(word)].append(word)
        self.spelled.pop("", None)
        self.sorted = sorted(self.spelled)

    def __contains__(self, word):
        return letters(word) in self.spelled

    def between(self, low, high):
        return self.sorted[bisect.bisect_left(self.sorted, low):bisect.bisect_right(self.sorted, high)]

    def nearest(self, raw, candidates):
        """The candidate that `raw` most probably stands for, or None."""
        shape = re.sub(r"[^a-z?]", "", re.sub(r"[^\w\s-]|\d", "?", re.sub(f"[{re.escape(STRESS)}]", "", scan.plain_marks(raw))))
        limit = max(0.9 if self.headwords else 0.7, min(2.5, 0.28 * len(shape)))
        best = None
        for word in candidates:
            less = limit if word in self.headwords else limit - 0.6 if self.headwords else limit
            for form, more in _printed(word):
                if less - more < 0 or abs(len(form) - len(shape)) > less - more + 1:
                    continue
                d = more + difference(shape, form, less - more)
                if d <= less:
                    best, limit, less = word, d + limit - less - 1e-9, d - 1e-9
        return best


def in_order(words):
    """The positions of a longest run of `words` ((position, letters), ...) that is in alphabetical order."""
    tops, positions, before = [], [], {}
    for i, word in words:
        j = bisect.bisect_right(tops, word)
        before[i] = positions[j - 1] if j else None
        tops[j:j + 1], positions[j:j + 1] = [word], [i]
    out, i = [], positions[-1] if positions else None
    while i is not None:
        out.append(i)
        i = before[i]
    return out[::-1]


def spell(raw, plain, vocabulary):
    """The word `plain` (letters only) as it should be written: hyphens, spaces and capitals as the book has them."""
    shown = re.sub(rf"(?!'s\s)[{re.escape(STRESS)}]", "", scan.plain_marks(raw, lower=False)).strip(" ?!,.;:")
    options = sorted(vocabulary.spelled.get(plain, [shown]), key=lambda w: (len(w), w))
    if re.search(r"\w-\w{1,2}$", shown) and shown.lower() not in options:
        shown = shown.replace("-", "")  # "alg-a, n. (pl. -ae)" only shows where the ending begins
    if letters(shown) == plain and not re.search(r"[^A-Za-z&' -]", shown) and (" " not in shown or shown.lower() in options
                                                                                                  or re.search("[&']", shown)):
        mixed = re.search(r"[a-z][A-Z]", shown)
        return shown.lower() if mixed else shown
    word = options[0]
    return word[0].upper() + word[1:] if shown[:1].isupper() else word


def headwords(raws, vocabulary):
    """For each raw entry its headword (letters only) or None."""
    plain = [letters(r.forms[0]) if r.forms else "" for r in raws]
    steady = in_order([(i, w) for i, w in enumerate(plain) if len(w) > 1 and w in vocabulary.spelled])
    out = [None] * len(raws)
    for i in steady:
        out[i] = plain[i]
    for n, i in enumerate(steady + [len(raws)]):
        first = steady[n - 1] + 1 if n else 0
        low = plain[steady[n - 1]] if n else ""
        high = plain[i] if i < len(raws) else "zzzz"
        candidates = vocabulary.between(low, high) if first < i else []
        for k in range(first, i):
            out[k] = vocabulary.nearest(raws[k].forms[0], candidates) if raws[k].forms else None
            if out[k] is None and low <= plain[k] <= high and len(plain[k]) > 3 and raws[k].classes and _sound(raws[k].forms[0]):
                out[k] = plain[k]  # a word that the list does not have
            if out[k] is None and raws[k].classes and plain[k] in vocabulary.headwords and plain[k][:2] in (low[:2], high[:2]):
                out[k] = plain[k]  # between two words of which one was misread
    return out


def _sound(form):
    """Whether a reading looks like a word: nothing in it but letters, marks of stress and at most one hyphen or space in a row."""
    return re.fullmatch(rf"-?{SMALL}[^\W\d_{re.escape(STRESS)}]*(?:[{re.escape(STRESS)} -]*{SMALL}+)*-?", scan.plain_marks(form)) is not None \
        and re.search("[aeiouy]", letters(form)) is not None


def spellings(raw, word, vocabulary):
    """All spellings of a headword. `word` is its settled form, `raw.forms` are the readings."""
    out = [word]
    for form in raw.forms[1:]:
        part = letters(form)
        base = letters(word)
        if form.startswith("-") or form.endswith("-"):
            fits = []
            for k in range(1, len(base)):
                made = base[:k] + part if form.startswith("-") else part + base[k:]
                if made in vocabulary.spelled and made != base:
                    fits.append((abs(len(made) - len(base)), -k if form.startswith("-") else k, made))
            if fits:
                out.append(spell("", min(fits)[2], vocabulary))
        elif part in vocabulary.spelled and part[:1] == base[:1]:
            out.append(spell(form, part, vocabulary))
        else:
            near = vocabulary.nearest(form, vocabulary.between(base[:2], base[:2] + "zzzz"))
            if near:
                out.append(spell("", near, vocabulary))
    return unique(out)


# --- Text -------------------------------------------------------------------------------------------------------------------


def plural(word):
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        return word[:-1] + "ies"
    return word + ("es" if re.search(r"(?:s|x|z|ch|sh)$", word) else "s")


def initials(text, word, vocabulary):
    """"p. post" as "parcel post", "pp." as "parcels", "s.-back" as "saddle-back"."""
    lower, upper = word[0].lower(), word[0].upper()
    if not lower.isalpha():
        return text
    text = re.sub(rf"\b([a-z]{{2,}}){lower}\.(?= [a-z])", lambda m: f"{m[1]} {lower}." if _ran_together(m[1], lower, vocabulary) else m[0],
                  text, flags=re.I)
    text = re.sub(r"\s?\((?:t\. ?& ?i|i\. ?& ?t)\.\)", "", text)
    text = re.sub(r"\((?:t\. ?& ?i|i\. ?& ?t)\.[,;]? ", "(", text)
    if lower == "f":
        text = re.sub(r"(?<=[^\s(])/\.(?=[\s,;:)'-]|$)", " /.", text)  # "one's/." is "one's f."
    else:
        text = re.sub(r"(?<![\w.&'-])f\. (?=[\w'*(-])", "from ", text)
    text = re.sub(r"(\d(?:st|nd|rd|th)) c\.", r"\1 century", text)
    text = re.sub(rf"(?<![\w.&'-]){lower}\.(?=[a-z]{{3}})", f"{lower}. ", text)
    if lower not in "ad":  # "for a. house" is the article, but in DARK "a." may be a misread "d."
        text = re.sub(r"(?<![\w.&'-])a\.(?= [a-z]{2})(?! (?:only|also|usu|now|often|with|in|or|and)\b)", "a", text)
    none = r"(?!)"
    marks = re.compile(rf"(?<![\w.&'-])(?:(?P<one>[{lower}{upper}])|(?P<two>{lower}{lower}|{upper}{lower}))"
                       r"\.(?=['-]\w|[\s,;:)!?\[]|$)(?! ?[a-z]\.)"
                       rf"|(?<![\w.&'-])(?:(?P<misread>{MISREAD_INITIALS.get(lower, none)})|(?P<misread_two>{MISREAD_PLURALS.get(lower, none)}))"
                       r"\.(?=['-]\w|[,;:)]| [a-z(]|$)(?! ?(?:[a-z]\.|or\b|&))")

    def full(m):
        if text[max(0, m.start() - 1):m.start()] == "(" and text[m.end():m.end() + 1] in "),":
            return m[0]  # "(n.)"
        if len(m["misread"] or "") > 1 and m.end() == len(text):
            return m[0]  # "... that one comes to."
        out = upper + word[1:] if m[0][0] == upper and not m["misread"] else word
        return plural(out) if m["two"] or m["misread_two"] else out

    return marks.sub(full, text)


def _ran_together(word, initial, vocabulary):
    known = vocabulary.spelled if vocabulary else ()
    return word.lower() in known and word.lower() + initial not in known and word.lower() + initial not in WORDS


def capitals(text, vocabulary):
    """Words in small capitals are references: in lower case, without the number of the homograph."""
    def lower(m):
        word, rest = m[1], m[2] or ""
        if word in KEEP_CAPITALS or word in LANGUAGES or len(word) < 2:
            return m[0]
        if word.endswith("I") and word[:-1] in vocabulary and word not in vocabulary:
            word = word[:-1]
        return word.lower() + re.sub(r"^[\d!?*°®, ]+(?:\s?\(\d\))?", "", rest)

    text = re.sub(r"(?<![\w.])([A-Z][A-Z'æœ-]*[A-Z])((?: ?\d(?:, ?\d)+|[\d!?*°®]*)(?:\s?\(\d\))?)(?!\w|\.[A-Z])", lower, text)
    text = re.sub(r"([a-z]{2})\d{1,2}(?![\w])", r"\1", text)
    # "expresSION" and "PREsent": partly small capitals
    return re.sub(rf"(?<!\w){SMALL}+(?!\w)", lambda m: m[0].lower() if re.search(r"[a-zé][A-Z]{2}|[A-Z]{2}[a-z]", m[0]) and
                  m[0] not in LANGUAGES else m[0], text)


def places(text):
    """Parts of the world and churches written out, before their letters are taken for the word itself: "S.-Amer.", "R.-C. Ch."."""
    text = re.sub(rf"(?<![\w.])([NSEW])\. ?(?:- ?([EW])\. ?)?-? ?(?=(?:{LANDS})\b)", lambda m: "-".join(COMPASS[x] for x in m.groups() if x) + " ", text)
    text = re.sub(r"(?<![\w.])R\. ?-?C\.?(?=[\s,;)-]|$)", "Roman Catholic", text)
    text = re.sub(r"(?<![\w.])Ch\. of Eng(?:\.|land)", "Church of England", text)
    text = re.sub(rf"(?<![\w.])({'|'.join(NAMES)})\.(?!\w)", lambda m: NAMES[m[1]], text)
    text = re.sub(r"(?<![\w.])c\. ?(?=1\d{3}(?!\d))", "about ", text)
    return re.sub(r"(?<![\w.])(e|i)\. (g|e)\.", r"\1.\2.", text)


def expand(text, words):
    def full(m):
        key = m[1]
        out = words.get(key) or words.get(key[0].lower() + key[1:])
        if not out:
            return m[0]
        return out[0].upper() + out[1:] if key[0].isupper() and key not in words else out

    text = re.sub(r"(?<![\w.-])([A-Za-z]\.[a-z]|[A-Za-z]+)\.(?!\w)", full, text)
    return re.sub(r"(?<![\w.-])(vbl|vb|vbs|wd|wds)(?![\w.])", lambda m: words.get(m[1], m[1]), text)


def even(text):
    """The text without brackets that have no partner. A partner of the other kind is changed."""
    out, opened = list(text), []
    for i, c in enumerate(text):
        if c in "([":
            opened.append(i)
        elif c in ")]":
            out[i] = {"(": ")", "[": "]"}[text[opened.pop()]] if opened else ""
    for i in opened:
        out[i] = ""
    return "".join(out)


def sentence(text):
    text = re.sub(r",(?= \()", "", text)
    text = re.sub(r"\s+", " ", even(text)).strip(" ,;:.|_*'\"")
    text = re.sub(r"^-+(?!\w)|(?<!\w)-+$", "", text).strip(" ,;:.")
    text = re.sub(r"[*_\\{}<>|]|--", "", text)
    if not re.search(r"\w", text):
        return ""
    text = "Same as " + text[1:].lstrip() if text.startswith("=") else text
    return text[0].upper() + text[1:] + ("" if text[-1] in "!?" else ".")


NEW_CLASS = re.compile(r"\((?:Vbs?|vb|[Nn]|[Aa]dj|[Aa]dv|[Pp]ron|[Pp]rep|[Cc]onj|[Ii]nt|[Pp]art)\.?\) (?!or\b|and\b|&)(?=[\w(])")


def divide(text):
    """The senses of a definition: parts between semicolons and full stops that stand outside brackets. "(Vb)" begins a new one."""
    ends, closed = {}, []
    for i, c in enumerate(text):
        if c in "([":
            closed.append(i)
        elif c in ")]" and closed:
            ends[closed.pop()] = i
    out, start, i = [], 0, 0
    while i < len(text):
        c = text[i]
        if i in ends:
            if NEW_CLASS.match(text, i):
                out.append(text[start:i])
                start = i
            i = ends[i]
        elif c == ";" or (c == "." and _ends(text, i)) or (c == ":" and re.match(r": \([A-Z]", text[i:])):
            out.append(text[start:i])
            start = i + 1
        i += 1
    out.append(text[start:])
    return out


def _ends(text, i):
    """Whether the full stop at `i` ends a sentence, not an abbreviation."""
    before = re.search(r"([\w.]+)[)\]!?']*$", text[:i])
    if not before or (len(before[1]) < 2 and not re.fullmatch(r"\d\)", before[0])) or before[1].lower() in WORDS or re.fullmatch(r"([a-z])\1", before[1]):
        return False
    return re.match(r"\. (?:\d{1,2}\. ?)?[A-Z]" if before[1] == "etc" else r"\. (?:\d{1,2}\. ?)?[A-Z(]", text[i:]) is not None


def labels_of(text):
    """The labels in "Naut., usu. pl.", or None when it is another remark."""
    out, real = [], False
    for part in re.split(r"\s*[,;]\s*", text.strip(" .,")):
        key = part.lower().strip(" .")
        if key in CLASS_LABELS:
            out.append(CLASS_LABELS[key])
            real = True
            continue
        key = re.sub(r"[.,]? +", " ", key)
        words = [key] if key in LABELS else key.split()
        for w in words:
            if w not in LABELS and w not in LABEL_WORDS and w not in LINK_WORDS:
                return None
        names = [LABELS.get(w, w) for w in words]
        real = real or any(n not in LINK_WORDS for n in names)
        out.append(" ".join(names))
    return unique(out) if real else None


# --- Derived words and origin -----------------------------------------------------------------------------------------------

INTRODUCTION = re.compile(r"(?:(?<=[\s,;.(])|^)(?:[Hh]ence|[Ww]hence|[Ss]o)(?: or cogn\.?,?)?[,.]? ")
_DERIVED = r"nn?|aa?|ad ?[vV]v?|adr|adj|vv?\. ?[ti]|v|pron|int"
# A derived word, then numbers of notes and endings ("2", "?", "'", "(2)"), then its sound or use in brackets
DERIVED_WORD = re.compile(rf"\s*[,.;&]?\s*(?:(?:&|or) )?(?:\(-\)\s?)?(\(?-?[^\W\d_][^\s,;.()]*?(?:\([^\W\d_]{{1,3}}\)[^\s,;.()]*?)*)"
                          rf"(?:\s?[\d½¼¾²³¹!?°®*\"'«»<>^•|\\-]{{1,3}}(?=[\s,;.(]|$|(?:{_DERIVED})\b))?(?:\s?\((?:[\dl\]](?:, ?[\dl])*)?\))?"
                          rf"(?:\s?\((?:-[^()]{{1,10}}|[a-z, ]+)\))?(?=[\s,;.(]|$|(?<=[^a-z])(?:{_DERIVED})[.,])")
DERIVED_CLASS = re.compile(rf"\s*,?\s*(?:&\s)?({_DERIVED})(?:[.,]|(?=\s*$))(?: ?(?:&|,) ?(nn?|aa?|adv|v\. ?[ti]|[ti])\.)*")
CLASS_BY_ENDING = {"ly": "adverb", "ness": "noun", "less": "adjective"}


def derived(text, word, vocabulary):
    """(text without the derived words, [(derived word, part of speech), ...])"""
    out, found = "", []
    while True:
        m = INTRODUCTION.search(text)
        if not m:
            return out + text, found
        at, waiting, end, words = m.end(), [], None, []
        while True:
            c = DERIVED_CLASS.match(text, at)
            if c and waiting:
                name = "adverb" if re.match("ad ?[vVr]", c[1]) else CLASSES[re.sub(r"[. ]+", " ", c[1]).strip()]
                words += [(w, name) for w in waiting]
                waiting, at, end = [], c.end(), c.end()
                continue
            w = DERIVED_WORD.match(text, at)
            if not w or len(waiting) > 5:
                break
            waiting.append(w[1])
            at = w.end()
            ending = re.search("(?:ly|ness|less)$", letters(w[1]))
            if ending and re.match(r"\.(?=[\s,]|$)", text[at:]) and re.search(rf"[{re.escape(STRESS)}]|[a-z][A-Z]", w[1]):
                words.append((w[1], CLASS_BY_ENDING[ending[0]]))  # "Hence su'ppleNESS."
                waiting, at, end = [], at + 1, at + 1
        if end is None:
            out, text = out + text[:m.end()], text[m.end():]
            continue
        for raw, name in words:
            made = (_derived_word(raw, word, vocabulary) or "").strip("-")
            if made and letters(made) != letters(word) and (made, name) not in found:
                found.append((made, name))
        out, text = out + text[:m.start()].rstrip(" ,(;") + ("." if text[:m.start()].rstrip()[-1:] == "." else ""), text[end:]


def _derived_word(raw, word, vocabulary):
    """The derived word that was read as `raw`. It has to begin like the headword."""
    plain, base = letters(raw), letters(word)

    def alike(other):
        same = len(os.path.commonprefix([other, base]))
        return same >= 0.55 * len(base) or (same > 4 and same >= 0.6 * len(other))

    if len(plain) < 4:
        return None
    same = len(os.path.commonprefix([plain, base]))
    if plain in vocabulary.spelled and (alike(plain) or same > 2 and len(plain) >= len(base)):
        return spell(re.sub(r"[()]", "", raw), plain, vocabulary).lower()
    if same < 2:
        return None
    start = plain[:max(2, same - 1)]
    return vocabulary.nearest(raw, (w for w in vocabulary.between(start, start + "zzzz") if alike(w)))


ORIGIN_MARKS = {"f", "cf", "prec", "foll", "perh", "prob", "obs", "med", "mod", "ult", "orig", "etym", "var", "dim", "pl", "comb", "cogn", "ref"}
LANGUAGE = "(?:" + "|".join(sorted(LANGUAGES, key=len, reverse=True)) + r"|med|mod|obs|prec|foll|foil|as|late|name|native|dial|imit)"
# The beginning of an origin whose bracket was misread: "If. F", "(perh. f. OF", "II. L", "¡OE cinc", "(L, genit.", "labbr. of"
OPEN = r"[\[({‹¡!|IlJ1i]"
REMARK = r"(?:perh|prob|app|ult|orig|irreg|imit|abbr|prec|foll|etym|var|dim|named|cogn|corrupt)"
OLD = r"(?:OE|ME|OF|AF|ONF|LL|ON|OHG|MHG|Gk|com\.-Teut)"
NEW = r"(?:L|F|It|Sp|Port|Du|G|E|Hind|Arab|Pers|Skr|Turk|Heb|Russ)"
ORIGIN = re.compile(rf"(?<=[.)\]!?,;:] )(?:{OPEN}{{0,2}}\s?(?:(?:{REMARK}|short|mod|med|obs|late)\b\.?,? ?)*[fFIltJ]{{1,2}}\. ?{LANGUAGE}\b"
                    rf"|{OPEN}f\. (?=\S)|{OPEN}?\s?{OLD}\b(?=[ ,.:])|{OPEN}{NEW}\b(?=[ ,.\]])|{OPEN}{REMARK}\b(?=[., ]))")


def _closing(text, at):
    """The position of the bracket that closes the one at `at`, or None."""
    depth = 0
    for i in range(at, len(text)):
        depth += (text[i] in "[(") - (text[i] in ")]")
        if depth == 0:
            return i
    return None


def _start_of_origin(text):
    """Where the origin begins, or None."""
    def explained(at):
        return re.search(r"[a-z]{3}", re.sub(r"\([^)]*\)", "", text[:at]))

    real = text.rfind("[")
    for m in ORIGIN.finditer(text):
        at = m.start()
        if real < 0 and not explained(at):
            continue  # the article explains an ending: "-lic, suf. f. OE -lic ..."
        if at >= real >= 0:
            break
        closed = _closing(text, at) if text[at] in "[(" else None
        if closed and re.search(r"\w{3}", text[closed + 1:]):
            continue  # a remark in the middle
        if real < 0 or "]" not in text[at:real]:
            return at
    if real >= 0:
        return real
    if not text.endswith("]"):
        return None
    ends = [m.end() for m in re.finditer(r"([\w'-]+)[.)]+ (?=\S)", text) if m[1] not in ORIGIN_MARKS]
    return ends[-1] if ends and explained(ends[-1]) else None


def origin_of(text):
    """(text without the origin, origin)"""
    text = re.sub(r"\s*(?:[\[(f]\s?[?!]|\[)\W*[JjIl]?\W*$", "", text)  # "[?]": unknown
    at = _start_of_origin(text)
    if at is None:
        return text, ""
    end = text.find("]", at) + 1 or len(text)
    if text[at] == "[":
        end = (_closing(re.sub(r"[()]", "_", text), at) or len(text)) + 1
    inner = text[at:end]
    if text[at] in "IlJ1i":
        inner = re.sub(rf"^[IlJ1i]{{1,2}},? ?(?=[fFtIlJ]\.|{OLD}\b|{NEW}\b|{REMARK}\b)", "", inner)
    inner = re.sub(r"[\]}|/•\s]+$", "", re.sub(r"^[\[({‹¡!|]\s*", "", inner))
    if inner.count("(") < inner.count(")") or re.search(r"[a-z]{2}[JIj]$", inner):
        inner = re.sub(r"[)JIj!]$", "", inner)
    return text[:at] + " " + text[end:], inner


def languages(text):
    """The names of languages written out."""
    return re.sub(rf"(?<![\w-])({'|'.join(sorted(LANGUAGES, key=len, reverse=True))})(?:\.(?!\w)|(?![\w.'-]))(?!\. ?[A-Z]\.)",
                  lambda m: LANGUAGES[m[1]], text)


def write_origin(text, vocabulary):
    text = scan.signs(text)
    text = re.sub(rf"(?<![\w.-])[IltFJif]{{1,2}}\. ?(?=(?:{LANGUAGE}|[I1l]|prce|pree)\b)", "f. ", text)
    for read, meant in MISREAD_ORIGIN:
        text = re.sub(read, meant, text)
    text = capitals(text, _NO_WORDS)
    text = languages(text)
    text = expand(text, ORIGINS)
    text = re.sub(r"[*_\\{}<>|]|--", "", even(text))
    text = re.sub(r"\s+", " ", re.sub(r"^- |\s-$", " ", text)).strip(" ,;:!?'\"")
    text = text if text.endswith("etc.") else text.rstrip(".")
    return text if re.search(r"[^\W\d_]{2}", text) else ""


_NO_WORDS = Vocabulary(())


# --- Entries ----------------------------------------------------------------------------------------------------------------


def build(raw, word, vocabulary):
    """(keys, entry) or None"""
    other = OTHER_CLASSES.get("".join(raw.classes))
    names, objects = class_names(raw.classes[0]) if raw.classes and not other else ([], [])
    pos = other or (", ".join(names[:-1]) + " & " + names[-1] if len(names) > 1 else "".join(names))
    body, origin = origin_of(raw.body)
    body, words = derived(re.sub(r"(?<= )»(?=[.,])", "n", body), word, vocabulary)
    body = places(scan.signs(body))
    common, senses = list(objects), []
    while True:  # "(archaic)" or "(pl. -eys)" beside the part of speech
        m = re.match(r"\s*[,.]?\s*\(([^()]{1,70})\)\s*(?=[.,;:(=A-Z]|$)", body)
        if not m:
            break
        found = labels_of(m[1])
        if found:
            common += found
        elif not re.search(r"-|\bpr\b|past|pl\.|p\.p", m[1]):
            break
        body = body[m.end():]
    for part in divide(body):
        part = re.sub(r"^\W*\(?\d\)\s*|^\W*\d\. (?=[A-Z])", "", part).lstrip(" ,.:")
        labels = []
        while True:
            m = re.match(r"\(([^()]{1,50})\)[,.:]?\s*", part)
            found = labels_of(m[1]) if m else None
            if not found:
                break
            labels += found
            part = part[m.end():]
        part = expand(capitals(initials(part, word, vocabulary), vocabulary), {k: v for k, v in WORDS.items() if k != word[:1].lower()})
        part = re.sub(r"\(([^()]{1,30})\.\)", lambda m: f"({CLASS_LABELS[m[1].lower()]})" if m[1].lower() in CLASS_LABELS else m[0], part)
        part = re.sub(r"\(([A-Z][^()]{1,50})\)", lambda m: f"({', '.join(labels_of(m[1]) or [m[1]])})", part)
        if word.startswith("-") or word.endswith("-"):
            part = languages(re.sub(rf"\bf\. ?(?={LANGUAGE}\b)", "from ", part))
        part = sentence(part)
        if len(part) > 2:
            senses.append(sense(part, unique([*common, *labels])))
    if words:
        listed = sentence(", ".join(f"{w} ({name})" for w, name in words))
        senses.append(sense(listed, ["derived"]))
    if not senses:
        return None
    forms = spellings(raw, word, vocabulary)
    keys = unique([*forms, *_optional(raw.forms[0], forms[0], vocabulary), *(w for w, _ in words)])
    return keys, entry(word, senses, pos, origin=write_origin(origin, vocabulary))


def _optional(form, word, vocabulary):
    """"wag(g)on" is also "wagon"."""
    if not re.search(r"\w\(\w+\)|^\(\w+\)", form):
        return []
    short = letters(re.sub(r"\([^)]*\)", "", form))
    return [spell("", short, vocabulary)] if short in vocabulary.spelled else []


NEXT_ENTRY = re.compile(r"(?:(?<=\])|(?<=\]\.)) (?:\S{1,2} |[.,•*])?(?=[a-z][a-z'•*-]+[\d¹²³*!]?(?: \([^)]*\))?, ?\.?(?:n|[vV]\. ?[ti]|a|adv)\.[,&\s])")


def _paragraphs(paragraphs):
    """(page, text) for each article."""
    for page, text in _joined(paragraphs):
        for part in NEXT_ENTRY.split(text):
            yield page, part


def _joined(paragraphs):
    """(page, text) with every paragraph that goes on joined to the one before."""
    page, text = None, ""
    for number, starts, more in paragraphs:
        more = clean(more)
        if text and not starts:
            text = scan.join([text, more], ())
            continue
        if text:
            yield page, text
        page, text = number, more
    if text:
        yield page, text


MEMBER = re.compile(r"(?:(?<=[;:.,)] )|(?<=So )|(?<=\(\d\) in )|(?<=^ )|^)([a-z][a-z'•*^-]{4,28}(?:\([a-z]+\))?)(?:,(?= [a-z=(])|,? (?=[a-z]+\.))")
MANY = 10  # so many words with the same beginning are a list
SECTION = re.compile(r"(?<=[.;)\w]) (?=\d{1,2}\. ?[A-Z])")


def members(raw, vocabulary):
    """(the article itself, the words that it explains besides, as [(raw entry, word), ...])

    The articles on "over-", "quadri-" and the like do that, and so do the lists of words that only refer to them.
    """
    first = raw.forms[0]
    reference = re.match(r"\W*s[ec][ec] ([A-Za-z]{3,6})-", raw.body)
    article = first.endswith("-") or re.match(r"\W*(?:\w+ )?comb\b", raw.body)
    prefix = letters(reference[1] if reference else first)
    found = [m for m in MEMBER.finditer(raw.body) if len(prefix) > 2 and letters(m[1]).startswith(prefix[:3])]
    if not (reference or article):
        if len(found) < MANY:
            return raw, []
        prefix = os.path.commonprefix([prefix, *(letters(m[1]) for m in found)])  # "superabound v.i., 2d; superadd v.t., 2c; ..."
    elif len(found) < 3:
        return raw._replace(forms=[*raw.forms, *(m[1] for m in found if letters(m[1]) in vocabulary.spelled)]), []

    def explained(text):
        text = re.sub(r"^\W*\d ?[a-dl]?(?: \(L[^)]*\))?(?=[,;. ]|$)", "", re.sub(rf"-{SMALL}[^\s,;]* {CLASS}(?: ?(?:&|,) ?[ti]\.)?", "", text))
        return text if re.search(r"[a-z]{3}", re.sub(prefix, "", text, flags=re.I)) else f" See {prefix}-."

    own, out, together = [raw.body[:found[0].start()]], [], []
    for m, end in zip(found, [m.start() for m in found[1:]] + [len(raw.body)]):
        listed = CLASS_LIST.match(raw.body, m.end())
        text, *more = SECTION.split(raw.body[listed.end() if listed else m.end():end], 1)
        own += more
        if not reference and re.fullmatch(r"[\s,.&]*", text):
            together.append((m, listed))  # "superfluous a., superfluously adv., more than enough"
            continue
        others = [n for n, _ in together[1:]] + [m] if together else []
        m, listed = together[0] if together else (m, listed)
        together = []
        plain = letters(m[1])
        if plain not in vocabulary.spelled:
            plain = vocabulary.nearest(m[1], vocabulary.between(prefix, prefix + "zzzz")) or (plain if _sound(m[1]) else None)
        if plain:
            forms = [*_spellings(m[1]), *(n[1] for n in others if letters(n[1]) in vocabulary.spelled)]
            out.append((Raw(raw.page, forms, [listed[0]] if listed else [], explained(text)),
                        spell(re.sub(r"[()]", "", m[1]), plain, vocabulary)))
    return raw._replace(body=" ".join(own) if article and not reference else f" See {prefix}-." if reference else explained(own[0])), out


ENDINGS = set("able ally ers ery est eth ful ing ings ion ish ism ist ity ive less ment ness ous".split())


def compounds(raw, word, vocabulary):
    """What an article explains between its senses: "football, large ball; f.-bath, washing of feet", as [(raw entry, word), ...]"""
    if not re.fullmatch("[A-Za-z]{2,}", word):
        return
    made = re.compile(rf"\W*(?:\d\. )?(?P<made>[{word[0]}{word[0].upper()}]{word[1:]}[ -]?(?P<second>{SMALL}[\w'•*-]{{2,20}}))(?:, (?=\S)| (?=\())")
    body = initials(places(scan.signs(origin_of(raw.body)[0])), word, vocabulary)
    for part in divide(body):
        m = made.match(part)
        if not m or m["second"] in ENDINGS or letters(m["second"]) not in vocabulary.spelled or letters(m["made"]) not in vocabulary.spelled:
            continue
        text, forms = part[m.end():].strip(), [m["made"]]
        while True:  # "butterfly-nut, -screw, (mech.) with wings"
            more = re.match(rf"-({SMALL}[\w'•*-]{{2,20}})(?:, (?=\S)| (?=\())", text)
            if not more:
                break
            text = text[more.end():]
            if letters(word + more[1]) in vocabulary.spelled:
                forms.append(f"{word}-{more[1]}")
        if _closing(text, 0) == len(text) - 1:
            text = text[1:-1]
        if re.search("[a-z]{3}", text):
            others = [w for form in forms for w in sorted(vocabulary.spelled[letters(form)], key=len)]
            yield Raw(raw.page, [*forms, *others], [], " " + text), spell(m["made"], letters(m["made"]), vocabulary)


def settled(paragraphs, vocabulary):
    """(raw entry, headword) for everything that could be read, in the order of the book."""
    body, addenda = [], []
    for page, text in _paragraphs(paragraphs):
        if re.match(r"Abbreviations? \(|THESE addenda|For material of both|References to articles", text):
            continue
        part = addenda if page >= ADDENDA else body
        raw = split_head(text)
        if raw and raw.forms:
            part.append(raw._replace(page=page))
        elif part and not re.match(r"[A-Z]", text) and not part[-1].body.rstrip().endswith("]"):
            part[-1] = part[-1]._replace(body=part[-1].body + " " + text)
    for part in (body, addenda):
        found = headwords(part, vocabulary)
        own = set(found)
        for raw, plain in zip(part, found):
            if plain and raw.body:
                raw, inside = members(raw, vocabulary)
                word = spell(re.sub(r"[()]", "", raw.forms[0]), plain, vocabulary)
                yield raw, word
                yield from inside or (c for c in compounds(raw, word, vocabulary) if letters(c[1]) not in own)


def entries(paragraphs, known, headwords=()):
    vocabulary = Vocabulary(known, headwords)
    for raw, word in settled(paragraphs, vocabulary):
        made = build(raw, word, vocabulary)
        if made:
            yield made


def records(folder):
    known = scan.known_words(folder)
    return entries(scan.paragraphs(folder, known), known, scan.known_words(folder, "headwords.txt"))
