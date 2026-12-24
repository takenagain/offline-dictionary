# The reference dictionaries

Seven of the English packs come from finished books and collections. They do not change every month, so `build_packs.py` does not build them. `build_reference.py` builds them by hand, and `reference.json` puts them into the catalogue.

| Pack | Work | Licence of the data |
|---|---|---|
| `concise-oxford-1911` | *The Concise Oxford Dictionary of Current English*, H. W. and F. G. Fowler, 1911 | out of copyright |
| `modern-english-usage` | *A Dictionary of Modern English Usage*, H. W. Fowler, 1926 | out of copyright |
| `chambers-20c` | *Chambers's Twentieth Century Dictionary*, 1908 | out of copyright |
| `gcide` | GNU Collaborative International Dictionary of English 0.54 (Webster 1913 with additions) | GPL-3.0-or-later |
| `roget-1911` | *Roget's Thesaurus*, 1911 | out of copyright |
| `fernald-synonyms` | *English Synonyms and Antonyms*, J. C. Fernald, 1914 | out of copyright |
| `foldoc` | Free On-line Dictionary of Computing, 11 February 2025 | GFDL-1.1-or-later |

Current dictionaries of Oxford, Merriam-Webster, Collins and others are not here. Their licences do not allow a stored copy.

## Sources

Make one folder with a subfolder for each pack, named after the pack:

| Folder | Content | From |
|---|---|---|
| `concise-oxford-1911/` | a scanned book, see below | archive.org: [con00ciseoxforddicfowlrich](https://archive.org/details/con00ciseoxforddicfowlrich), and [conciseoxforddic00fowlrich](https://archive.org/details/conciseoxforddic00fowlrich) as the other copy |
| `modern-english-usage/` | a scanned book, see below | archive.org: [dictionaryofmode22fowl](https://archive.org/details/dictionaryofmode22fowl) |
| `chambers-20c/` | `pg37683.txt`, `pg38538.txt`, `pg38699.txt`, `pg38700.txt` | gutenberg.org ebooks [37683](https://www.gutenberg.org/ebooks/37683), [38538](https://www.gutenberg.org/ebooks/38538), [38699](https://www.gutenberg.org/ebooks/38699), [38700](https://www.gutenberg.org/ebooks/38700) |
| `gcide/` | the unpacked `gcide-0.54.tar.xz` | [ftp.gnu.org/gnu/gcide](https://ftp.gnu.org/gnu/gcide/) |
| `roget-1911/` | `roget13a.txt` | [gutenberg.org/files/3202](https://www.gutenberg.org/files/3202/) |
| `fernald-synonyms/` | `pg28900.txt` | gutenberg.org ebook [28900](https://www.gutenberg.org/ebooks/28900) |
| `foldoc/` | `foldoc.txt`: `gunzip -c foldoc.dict.dz > foldoc.txt` | the Debian package [dict-foldoc](https://deb.debian.org/debian/pool/main/d/dict-foldoc/) 20250211 |

The first lines of each parser in `sources/` say more about its source and what it leaves out.

## The scanned books

No typed text of the two Oxford books exists. The packs are made from two readings of the scans, which are compared line by line:

1. Download `…_abbyy.gz` of the scan from archive.org ("ABBYY GZ" in the list of files) and save it as `abbyy.gz`.
2. Download the PDF of the scan and read it again with the text recognition of macOS:

   ```
   swiftc -O tools/dictionaries/scans/read_pages.swift -o /tmp/read_pages
   /tmp/read_pages scan.pdf 1 1100 concise-oxford-1911/vision.jsonl
   ```

3. For the Concise Oxford, do the same with the other copy and put both files into `concise-oxford-1911/copy/`. Where the copies differ, the readings of both vote.
4. The first copy lacks the printed pages 348 and 349. `scans/insert_pages.py` takes them from the other copy.

`sources/scan.py` puts the text together. It decides by the words that the book itself uses often and by a list of English words, which `build_reference.py` makes from the Wiktionary pack. `sources/concise_oxford.py` and `sources/modern_english_usage.py` divide the text into entries.

The result reads well, but it is not proofread:

- A headword that stayed unreadable is left out with its text. About one paragraph in fifty is lost this way.
- A few letters are wrong, most of all in words from other languages and in the origins.
- In the Concise Oxford, abbreviations and the initial that stands for the headword are written out, so the text is not the printed one letter by letter.

## Building

```
cd tools/dictionaries
uv run build_reference.py --sources <folder> --wiktionary <unpacked wiktionary-en pack> --out dist --version YYYY-MM-DD
```

The Wiktionary pack supplies the inflected forms and the spellings of today: `ran` finds `run` and `goodbye` finds `good-bye` in every pack. The script writes `dist/<pack>.zip` and updates `reference.json` with sizes and checksums. `--only gcide,foldoc` builds a part of them. The Concise Oxford takes about six minutes, the others a minute or less.

To publish, upload the zips to the `dictionaries` release first, commit `reference.json`, then upload a new `catalog.json`. The monthly workflow adds the packs of `reference.json` to every later catalogue and leaves the zips alone.

`check_records.py` prints how many entries a parser finds, what looks wrong and a random sample:

```
python3 check_records.py gcide <folder>/gcide --sample 20
```

The tests need `orjson`: `uv run --with orjson python -m unittest discover tests`.

## Licences

- **GCIDE** is under the GNU General Public License, version 3 or later. The text of the licence is in [licences/GPL-3.0.txt](licences/GPL-3.0.txt). The source is `gcide-0.54` at the address above; `sources/gcide.py` and `build_reference.py` turn it into the pack.
- **FOLDOC** is copyright Denis Howe and is under the GNU Free Documentation License, version 1.1 or later, with no invariant sections and no cover texts. The text of the licence is in [licences/GFDL-1.3.txt](licences/GFDL-1.3.txt). The pack is a changed version: markup became plain text, and cross references became text or synonyms.
- The other works are out of copyright.
