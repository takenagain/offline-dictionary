# Dictionary pack format 1

A pack is one dictionary. Installed, it is a folder `dictionaries/<id>/` in the plugin folder. For download, it is a `.zip` with the same files at its root and nothing else.

## Files

- `manifest.json`: metadata and the list of blocks.
- `b0000.json.gz`, `b0001.json.gz`, …: the entries, as gzipped JSON arrays of about 700 KB before compression.

A lookup reads the manifest and then only the block that can hold the word.

## Manifest

| Field | Meaning |
|---|---|
| `format` | `1` |
| `id` | lower-case letters, digits and hyphens; also the folder name |
| `name` | shown as the heading of the dictionary's section |
| `language`, `languageName` | language of the headwords |
| `glossLanguage` | language of the definitions |
| `version` | compared as text with natural number order, so dates as `YYYY-MM-DD` work |
| `license`, `attribution`, `sourceUrl` | credit |
| `entryCount`, `bytes` | for display |
| `blocks` | `[{ "file": "b0000.json.gz", "first": "<first key in the block>" }, …]` in key order |

## Records

Each block is an array of records sorted by `k` in JavaScript string order (UTF-16 code units). Keys are unique in a pack.

Write a block as compact JSON (no spaces between the parts) with `k` as the first field of every record. The plugin then finds a word in the bytes of the block and parses only that record. A block whose first record has another form still works, but the plugin parses and rewrites the whole block each time it reads it.

```json
{ "k": "ran", "e": [], "f": ["run"] }
```

- `k`: the key. It is the headword after normalisation: Unicode NFC, curly and modifier apostrophes to `'`, Unicode hyphens to `-`, runs of white space to one space, trimmed, lower case.
- `e`: entries for the word itself (optional).
- `f`: keys of other entries that this one leads to (optional): the word it is a form of, another spelling, or the word it derives from.

An entry has `w` (headword as written), `p` (part of speech), `i` (pronunciation), `o` (etymology), `s` (senses), `y` (synonyms) and `a` (antonyms). A sense has `d` (definition), `t` (labels), `x` (examples), `y` and `a`. Only `w`, `s` and `d` are required.

## Catalogue

`catalog.json` is `{ "format": 1, "packs": […] }`. Each item has the manifest's fields except `blocks`, plus `url`, `zipBytes` and `sha256` of the zip.

## Building the published packs

`tools/dictionaries/build_packs.py` builds the packs that change, and the catalogue, from the Wiktionary extract at [kaikki.org](https://kaikki.org/dictionary/rawdata.html) and [Open English WordNet](https://github.com/globalwordnet/english-wordnet). The workflow `.github/workflows/dictionaries.yml` runs it once a month and replaces the files of the `dictionaries` release when a source has a newer version. GitHub pauses scheduled workflows in a repository without activity for 60 days; turn it on again in the Actions tab.

The packs made from finished books and collections are built by hand, see [reference-dictionaries.md](reference-dictionaries.md).
