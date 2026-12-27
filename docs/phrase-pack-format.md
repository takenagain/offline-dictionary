# Phrase pack format 1

A phrase pack is a set of sentences with a word index. The plugin, the website and the HTTP service read the same files with the same Rust code (`crates/phrase-core`).

Installed in the plugin, it is a folder `phrases/<id>/<version>/`. For download, it is a `.zip` with the same files at its root and nothing else. The website and the HTTP service use the folder.

## Files

- `manifest.json`: metadata and the list of blocks.
- `s0.bin`, `s1.bin`, …: the sentences, best examples first. A sentence has no stored number: its number is its place in this order.
- `t0.bin`, `t1.bin`, …: the word index.
- `users.bin`: the authors.

Every block is one gzip member with the plain ten-byte header `1f 8b 08 00 00 00 00 00 02 ff`. The names end in `.bin` so that no web server adds a `Content-Encoding`. Blocks are about 256 KB before compression and never more than 8 MB.

A search reads the manifest, one block for each word of the phrase, the sentence blocks of the page it shows, and `users.bin`.

## Manifest

| Field | Meaning |
|---|---|
| `format` | `1` |
| `id`, `name` | `tatoeba-en`, `Tatoeba (English)`; or `workplace-se`, `Workplace Stack Exchange` |
| `version` | date of the source export, `YYYY-MM-DD`; also the folder name |
| `attribution`, `license`, `licenseUrl` | credit, returned with every answer |
| `sentenceUrl` | the page of a sentence is this address followed by its id |
| `authorUrl` | only when authors have a page: this address followed by the number in `users.bin` |
| `licenses` | only together with `authorUrl`: `[{ "license", "licenseUrl" }, …]`, the licences that `users.bin` points to |
| `sentences`, `bytes` | number of sentences, and size of all blocks as stored |
| `blocks` | `{ "<file>": <CRC-32 of the unpacked bytes> }` |
| `firstSentences` | number of the first sentence of each `s` block |
| `firstWords` | first word of each `t` block, in UTF-8 byte order |

The checksum ties each block to its manifest. A block that is damaged, or that belongs to another version, is refused and never searched.

A change that an existing reader would misread needs a new `format` number. Readers refuse a number that they do not know.

## Blocks, unpacked

- **`s`**: JSON, `[[id, author, text], …]`. `author` is a place in `users.bin`.
- **`users.bin`**: JSON. In a pack without `authorUrl` it is `["name", …]`. In a pack with it, each entry is `["name", page number, place in licenses]`, so an author with sentences under two licences has two entries.
- **`t`**: the length of the word list (4 bytes, little-endian), the word list as JSON `[[word, start, length], …]` sorted by UTF-8 bytes, then the postings. `start` counts from the end of the word list.

A word's postings are pairs of variable-length integers (7 bits a byte, lowest first), in order of sentence and place:

1. how far this sentence is from the sentence of the posting before it (the first counts from 0);
2. `place << 2 | after`: the place of the word in its sentence, counted from 0, and how many words follow it, counted up to 3.

`after` is what makes `enjoy your *` correct. A `*` at the end must stand for a real word, and the index has to know that without reading the sentence. It is also why a phrase can end in at most three wildcards.

## Words

A word is a run of letters and digits, with apostrophes inside it. Case, the kind of apostrophe and the way an accent is stored make no difference. Hyphens and other punctuation separate words, so `time-off` and `time off` are the same phrase.

## Phrases

| Limit | Value |
|---|---|
| Length | 200 bytes |
| Words and wildcards together | 12 |
| Wildcards at the end | 3 |
| Results on a page | 50; a larger number gives 50 |

`*` stands for exactly one word. Wildcards at the start and in the middle are allowed, and one real word is required.

## Which sentences

Each source has its own pack, so that the credit and the licence of one never mix with the other.

**Tatoeba.** `crates/phrase-build` takes the English sentences that a self-declared native speaker owns, so each one has an author to credit. It drops repeats and the ids in `crates/phrase-build/blocked-tatoeba.txt`. Sentences of 6 to 22 words come first, those about Tom or Mary a little later, and authors take turns so that one of them does not fill the first page.

**Workplace Stack Exchange.** `tools/phrases/workplace.py` reads the public data dump. It takes questions and answers with a score of 10 or more, leaves out quotations, headings, tables and code, splits the rest into sentences, and keeps whole sentences of 6 to 22 words. It leaves out posts without an author to credit. `crates/phrase-build` then drops the posts in `crates/phrase-build/blocked-workplace.txt`, repeats, and every sentence whose words are already in the Tatoeba pack. The licence of a sentence is the one that the dump gives for its post: CC BY-SA 3.0 or 4.0.
