# /// script
# requires-python = ">=3.11"
# dependencies = ["orjson>=3.10"]
# ///
"""Build the plugin's dictionary packs from open data.

    uv run build_packs.py --wiktextract raw-wiktextract-data.jsonl.gz --wiktionary-version 2026-10-01 \
        --oewn <folder of the Open English WordNet JSON release> --oewn-version 2026 \
        --out dist [--base-url https://.../download/dictionaries] [--langs en,af]

Writes <out>/<packId>.zip for each dictionary plus <out>/catalog.json. The pack format is described in
docs/pack-format.md. Sources: Wiktionary via wiktextract/kaikki.org (CC BY-SA 4.0) and Open English WordNet (CC BY 4.0).
"""
import argparse, collections, gzip, hashlib, json, os, re, shutil, tempfile, unicodedata, zipfile

import orjson

LANGS = {
    "en": "English", "af": "Afrikaans", "ar": "Arabic", "cs": "Czech", "da": "Danish", "nl": "Dutch",
    "fi": "Finnish", "fr": "French", "de": "German", "el": "Greek", "he": "Hebrew", "hi": "Hindi", "hu": "Hungarian",
    "id": "Indonesian", "it": "Italian", "ja": "Japanese", "ko": "Korean", "la": "Latin", "zh": "Chinese",
    "nb": "Norwegian Bokmål", "fa": "Persian", "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian",
    "es": "Spanish", "sw": "Swahili", "sv": "Swedish", "ta": "Tamil", "te": "Telugu", "tr": "Turkish",
    "uk": "Ukrainian", "ur": "Urdu", "vi": "Vietnamese", "xh": "Xhosa", "zu": "Zulu",
}
BLOCK = 700_000  # target size of a block before compression, in bytes
BASE_URL = "https://github.com/takenagain/offline-dictionary/releases/download/dictionaries"
REFERENCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reference.json")
LABELS = {
    "archaic", "obsolete", "dated", "historical", "informal", "slang", "colloquial", "vulgar", "derogatory", "offensive",
    "figuratively", "literary", "poetic", "formal", "rare", "uncommon", "humorous", "euphemistic", "nonstandard",
    "proscribed", "dialectal", "regional", "US", "UK", "British", "Australia", "Canada", "Ireland", "Scotland",
    "South-Africa", "India", "New-Zealand", "transitive", "intransitive", "reflexive", "countable", "uncountable",
    "plural-only", "idiomatic",
}
POS = {"adj": "adjective", "adv": "adverb", "name": "proper noun", "intj": "interjection", "prep": "preposition",
       "conj": "conjunction", "pron": "pronoun", "det": "determiner", "num": "numeral", "abbrev": "abbreviation",
       "prep_phrase": "prepositional phrase", "adv_phrase": "adverbial phrase"}
SKIP_POS = {"character", "symbol", "punct"}


def norm(s):
    """Must match normalise() in the plugin."""
    s = unicodedata.normalize("NFC", s)
    s = re.sub("[\u2018\u2019\u02bc]", "'", s)
    s = re.sub("[\u2010\u2011]", "-", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def sort_key(k):
    return k.encode("utf-16-be", "surrogatepass")  # JavaScript string order


def clip(s, n):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def words(items, own, limit=24):
    out = []
    for i in items or ():
        w = (i.get("word") or "").strip()
        if w and w != own and w not in out and len(w) <= 60 and not w.startswith("Thesaurus:"):
            out.append(w)
    return out[:limit]


def etymology(text):
    if text.startswith("Etymology tree"):  # a graph flattened to one ancestor per line, then the prose
        text = text.split("\n")[-1]
    return clip(text, 400)


def wiktionary_entry(d):
    """(entry or None, [lemma words this is a form of]) for one wiktextract record."""
    senses, lemmas = [], []
    for s in d.get("senses", ()):
        of = [x["word"] for x in (s.get("form_of") or []) + (s.get("alt_of") or []) if x.get("word")]
        glosses = [g.strip() for g in s.get("glosses", ()) if g.strip()]
        if of:
            lemmas += of
            if s.get("form_of") or len(glosses) < 2:
                continue
        if not glosses:
            continue
        text = glosses[-1]
        if len(glosses) > 1 and len(glosses[0]) <= 90:
            text = f"{glosses[0].rstrip(' .:')}: {text}"
        sense = {"d": clip(text, 900)}
        labels = [t.replace("-", " ") for t in s.get("tags", ()) if t in LABELS]
        labels += [t for t in s.get("topics", ())[-1:] if t not in labels]
        if labels:
            sense["t"] = labels[:5]
        examples = [clip(x["text"], 220) for x in s.get("examples", ())
                    if x.get("type") == "example" and x.get("text") and "collocation" not in x.get("tags", ())]
        if examples:
            sense["x"] = examples[:2]
        for key, field in (("y", "synonyms"), ("a", "antonyms")):
            w = words(s.get(field), d["word"], 12)
            if w:
                sense[key] = w
        senses.append(sense)
    if not senses:
        return None, lemmas
    e = {"w": d["word"], "p": POS.get(d.get("pos", ""), d.get("pos", "").replace("_", " ")), "s": senses[:60]}
    ipa = next((x["ipa"] for x in d.get("sounds", ()) if x.get("ipa")), None)
    if ipa:
        e["i"] = ipa
    if d.get("etymology_text"):
        e["o"] = etymology(d["etymology_text"])
    for key, field in (("y", "synonyms"), ("a", "antonyms")):
        w = words(d.get(field), d["word"])
        if w:
            e[key] = w
    return e, lemmas


def read_wiktionary(path, langs, tmp):
    """Split the dump into one small file per language: lines of key TAB json([entry, lemmas])."""
    out = {c: open(os.path.join(tmp, c), "wb") for c in langs}
    rx = re.compile(rb'"lang_code": "([a-z-]+)"')
    with gzip.open(path, "rb") as f:
        for n, line in enumerate(f, 1):
            if n % 1_000_000 == 0:
                print(f"  {n // 1_000_000}M records", flush=True)
            # Cheap test first: translations and descendants also carry lang_code, so a hit is confirmed after parsing.
            if not any(m.decode() in out for m in rx.findall(line)):
                continue
            d = orjson.loads(line)
            code = d.get("lang_code")
            if code not in out or not d.get("word") or d.get("pos") in SKIP_POS:
                continue
            key = norm(d["word"])
            entry, lemmas = wiktionary_entry(d)
            lemmas = sorted({norm(x) for x in lemmas} - {key})
            if key and (entry or lemmas):
                out[code].write(orjson.dumps([key, entry, lemmas]) + b"\n")
    for h in out.values():
        h.close()


def collect(path):
    recs = {}
    for line in open(path, "rb"):
        key, entry, lemmas = orjson.loads(line)
        r = recs.setdefault(key, {})
        if entry:
            r.setdefault("e", []).append(entry)
        for x in lemmas:
            if x not in r.setdefault("f", []):
                r["f"].append(x)
    for key in [k for k, r in recs.items() if "f" in r]:  # keep only forms whose lemma has an entry
        r = recs[key]
        lemmas = [x for x in r["f"] if "e" in recs.get(x, {})]
        r["f"] = sorted(lemmas, key=lambda x: -sum(len(e["s"]) for e in recs[x]["e"]))[:6]  # ran: run before rin
        if not r["f"]:
            del r["f"]
            if "e" not in r:
                del recs[key]
    return recs


def wordnet(folder, forms):
    """Open English WordNet's JSON release, plus inflected forms (word -> lemma facts) taken from Wiktionary."""
    names = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}
    files = []
    for dp, _, fns in os.walk(folder):
        files += [os.path.join(dp, f) for f in fns if f.endswith(".json")]
    entries, synsets = {}, {}
    for p in sorted(files):
        b = os.path.basename(p)
        d = orjson.loads(open(p, "rb").read())
        if b.startswith("entries-"):
            entries.update(d)
        elif b != "frames.json":
            synsets.update(d)
    owner = {s["id"]: w for w, by in entries.items() for x in by.values() for s in x["sense"]}
    recs = {}
    for w, by in entries.items():
        for pos, x in by.items():
            senses = []
            for s in x["sense"]:
                syn = synsets[s["synset"]]
                sense = {"d": "; ".join(syn["definition"])}
                ex = [e if isinstance(e, str) else e.get("text", "") for e in syn.get("example", ())]
                ex = [clip(e.strip('"'), 220) for e in ex if e]
                if ex:
                    sense["x"] = ex[:2]
                y = [m for m in syn["members"] if m != w]
                if y:
                    sense["y"] = y[:16]
                a = [owner[i] for i in s.get("antonym", ()) if i in owner]
                if a:
                    sense["a"] = a
                senses.append(sense)
            e = {"w": w, "p": names[pos[0]], "s": senses}
            pr = x.get("pronunciation")
            if pr:
                e["i"] = "/" + pr[0]["value"].strip("/") + "/"
            recs.setdefault(norm(w), {}).setdefault("e", []).append(e)
            for form in x.get("form", ()):
                forms.setdefault(norm(form), []).append(norm(w))
    for k, lemmas in forms.items():
        ls = [x for x in dict.fromkeys(lemmas) if "e" in recs.get(x, {}) and x != k]
        if ls and "f" not in recs.get(k, {}):
            recs.setdefault(k, {})["f"] = ls[:6]
    return recs


def write_pack(recs, meta, out, base_url):
    pid = meta["id"]
    folder = os.path.join(out, "unpacked", pid)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    blocks, buf, size, total = [], [], 0, 0

    def flush():
        nonlocal buf, size, total
        name = f"b{len(blocks):04d}.json.gz"
        data = gzip.compress(b"[" + b",".join(x[1] for x in buf) + b"]", 9, mtime=0)
        open(os.path.join(folder, name), "wb").write(data)
        blocks.append({"file": name, "first": buf[0][0]})
        total += len(data)
        buf, size = [], 0

    for k in sorted(recs, key=sort_key):
        b = orjson.dumps({"k": k, **recs[k]})
        if buf and size + len(b) > BLOCK:
            flush()
        buf.append((k, b))
        size += len(b)
    flush()
    count = sum("e" in r for r in recs.values())
    manifest = {"format": 1, **meta, "entryCount": count, "bytes": total, "blocks": blocks}
    json.dump(manifest, open(os.path.join(folder, "manifest.json"), "w"), ensure_ascii=False)
    z = os.path.join(out, pid + ".zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:  # blocks are already compressed
        for f in sorted(os.listdir(folder)):
            zf.writestr(zipfile.ZipInfo(f, (1980, 1, 1, 0, 0, 0)), open(os.path.join(folder, f), "rb").read())
    data = open(z, "rb").read()
    print(f"{pid}: {count} words, {len(recs)} keys, {len(blocks)} blocks, {len(data) / 1e6:.1f} MB", flush=True)
    entry = {k: v for k, v in manifest.items() if k != "blocks"}
    return {**entry, "url": f"{base_url}/{pid}.zip", "zipBytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def catalogue(packs, reference=REFERENCE):
    """The published list: the packs built now, then the reference dictionaries that build_reference.py made."""
    with open(reference, encoding="utf-8") as f:
        return {"format": 1, "packs": packs + json.load(f)}


def main():
    ap = argparse.ArgumentParser()
    for a in ("--wiktextract", "--wiktionary-version", "--oewn", "--oewn-version", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--langs", default=",".join(LANGS))
    a = ap.parse_args()
    langs = [c for c in a.langs.split(",") if c]
    os.makedirs(a.out, exist_ok=True)
    packs = []
    with tempfile.TemporaryDirectory(dir=a.out) as tmp:
        read_wiktionary(a.wiktextract, langs, tmp)
        for c in langs:
            recs = collect(os.path.join(tmp, c))
            if c == "en":
                forms = collections.OrderedDict((k, list(r["f"])) for k, r in recs.items() if "f" in r)
                packs.append(write_pack(wordnet(a.oewn, forms), {
                    "id": "wordnet-en", "name": "WordNet (English)", "language": "en", "languageName": "English",
                    "glossLanguage": "en", "version": a.oewn_version, "license": "CC BY 4.0",
                    "attribution": "Open English WordNet, based on Princeton WordNet. Inflected forms from Wiktionary.",
                    "sourceUrl": "https://en-word.net/"}, a.out, a.base_url))
            packs.append(write_pack(recs, {
                "id": f"wiktionary-{c}", "name": f"Wiktionary ({LANGS[c]})", "language": c, "languageName": LANGS[c],
                "glossLanguage": "en", "version": a.wiktionary_version, "license": "CC BY-SA 4.0",
                "attribution": "Wiktionary contributors, extracted by wiktextract (kaikki.org).",
                "sourceUrl": "https://en.wiktionary.org/"}, a.out, a.base_url))
    json.dump(catalogue(packs), open(os.path.join(a.out, "catalog.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
