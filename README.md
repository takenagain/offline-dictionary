# Offline Dictionary

An Obsidian plugin that shows dictionary entries in the right sidebar. Highlight a word or phrase in a note, or search for one, and its definitions, synonyms and examples appear. Several dictionaries can be installed at once, in several languages. Words can be saved to a personal dictionary note.

Once a dictionary is installed, lookups work offline. The plugin works on desktop and iPad (no Node or Electron APIs).

## Using it

- **Open the view:** click the book icon in the ribbon, or run the command **Open dictionary**. The view opens in the right sidebar.
- **Look up a highlight:** with the view open, select one to six words on one line (up to 80 characters). After a short pause the entry appears. This works in Live Preview, Source mode, Reading view and PDFs. It is on by default; turn it off with **Look up highlighted text** in the settings.
- **Look up a selection or a word:** run **Look up selection**. With no selection, it looks up the word under the cursor. The editor right-click menu also has `Look up "…"`.
- **Search:** type in the search field at the top of the view. Suggestions appear as you type. Use the arrow keys and Enter to pick one, or Escape to close the list. A space and a hyphen are interchangeable while typing (`self loathing` finds `self-loathing`).
- **Read an entry:** each enabled dictionary that has the word gets its own section, headed by its name, with numbered senses, labels, examples, and clickable synonym and antonym chips. Long sense lists show five senses and a "Show all" button. Each section ends with its attribution and licence.
- **Example sentences:** with the example sentences installed, the bottom of the view shows how the phrase is used, with the phrase marked. Each source has its own section, and each sentence names its author and links to the page it comes from. `*` stands for any one word: `enjoy your *`.
- **Forms, spellings and derived words:** `ran` shows `ran: see run` followed by the entry for `run`. `favor` leads to `favour` in the same way, and `goodbye` to `good-bye` in the old dictionaries.
- **Nothing found:** a phrase offers each of its words as a lookup. A single word offers nearby entries from a prefix search.
- **History:** the back and forward arrows step through the words you looked up.
- **Save a word:** tap the star in the header. A word saved from a highlight keeps the sentence it came from and a link to its note. A word saved from search has no quote. Tap the star again to remove it. **Save selection to personal dictionary** does the same from a command.
- **Saved tab:** lists your saved words with their first definition. Filter by word or definition, sort newest first or A to Z, tap a word to look it up, or use the bin icon to remove it.

## Dictionaries and the settings

Open **Settings → Offline Dictionary**.

- **Dictionaries:** every installed dictionary, in lookup order. Use the toggle to enable or disable one, the arrows to reorder, **Update** when the catalogue has a newer version, and **Remove**.
- **Available dictionaries:** the list from the catalogue, grouped by language, with **Install**. Progress and errors show on each row.
- **Check for updates:** downloads the catalogue file (see *Network use*).
- **Catalogue URL:** where the catalogue file is. The default is `https://github.com/takenagain/offline-dictionary/releases/download/dictionaries/catalog.json`.
- **Check for updates weekly:** off by default. When on, the catalogue is downloaded at most once a week, when Obsidian starts.
- **Install from file:** installs a dictionary `.zip` that you downloaded yourself.
- **Example sentences:** installs, updates or removes each of the two sources. They are separate downloads of 44 MB (Tatoeba) and 11.5 MB (Workplace Stack Exchange). Neither needs the other, and the dictionaries need neither.
- **Look up highlighted text** and **Personal dictionary file** (default `Personal dictionary.md` in the vault root).

Installing a dictionary replaces an older copy of the same dictionary. The new version is checked against the catalogue's SHA-256 checksum before anything is written, and the manifest must be valid. The files are written in one order: blocks first, then the manifest. A dictionary whose blocks are missing or damaged (for example while sync is still copying them) shows "Still syncing or incomplete" in its own section. The other dictionaries keep working.

## Network use

The plugin makes network requests only in these cases:

1. You press **Check for updates**, or the weekly check runs (only if you turned it on). The plugin downloads the catalogue file from the catalogue URL, and `phrases.json` from the same folder.
2. You press **Install** or **Update**. The plugin downloads that `.zip` from the URL listed in the catalogue.

Nothing else is sent. There is no telemetry, and lookups never use the network. The catalogue and the dictionary download are plain HTTPS requests to the URLs you see in the settings.

## Available dictionaries

- **WordNet (English):** [Open English WordNet](https://en-word.net/), CC BY 4.0. Short definitions with synonyms.
- **Wiktionary:** English plus 35 other languages, with English definitions, from [wiktextract](https://kaikki.org/dictionary/rawdata.html), CC BY-SA 4.0. Many phrases, pronunciations and slang.

These are rebuilt monthly when a source has a newer version.

- **Concise Oxford Dictionary (1911)** and **Fowler's Modern English Usage (1926):** H. W. and F. G. Fowler, out of copyright. Read from scans by computer, so a few letters are wrong.
- **Chambers's Twentieth Century Dictionary (1908):** out of copyright.
- **GCIDE:** Webster's dictionary of 1913 with later additions, GPL-3.0-or-later.
- **Roget's Thesaurus (1911)** and **Fernald's Synonyms and Antonyms (1914):** out of copyright.
- **FOLDOC:** the Free On-line Dictionary of Computing, GFDL-1.1-or-later.

These do not change. [docs/reference-dictionaries.md](docs/reference-dictionaries.md) says where they come from and how they are made. Current dictionaries of Oxford, Merriam-Webster and other publishers are missing because their licences do not allow a stored copy.

The format is described in [docs/pack-format.md](docs/pack-format.md), so you can build your own.

## Example sentences

Two sources, each optional:

- **[Tatoeba](https://tatoeba.org/):** about 1.5 million everyday sentences, CC BY 2.0 FR, written by volunteers who say that English is their native language.
- **[Workplace Stack Exchange](https://workplace.stackexchange.com/):** about 185,000 sentences about work, from questions and answers with a score of 10 or more, up to April 2024. Each sentence links to its post, its author and its licence, CC BY-SA 3.0 or 4.0. Not all of the authors are native speakers.

Read them as examples and not as rules.

The search needs WebAssembly. An iPhone or iPad in Lockdown Mode has none; the view then says so, and the dictionaries work as always.

The same search also runs as a website and as an HTTP service. [docs/sentence-search.md](docs/sentence-search.md) says how to build, install, run and roll back all of it. The format is in [docs/phrase-pack-format.md](docs/phrase-pack-format.md).

## Where the files live

- **Dictionaries:** `.obsidian/plugins/offline-dictionary/dictionaries/<dictionary-id>/`, one folder per dictionary, holding `manifest.json` and compressed block files.
- **Example sentences:** `.obsidian/plugins/offline-dictionary/phrases/<source>/<version>/`, one folder for each source.
- **Settings, enabled flags and order:** `.obsidian/plugins/offline-dictionary/data.json`.
- **Personal dictionary:** an ordinary Markdown note, `Personal dictionary.md` by default. You can edit it by hand. Your own text is kept as it is when the plugin saves or removes a word. Removing a word that has text you wrote asks first.

Because the dictionaries sit inside the plugin folder, a sync plugin that copies the vault's configuration will also copy them. A second device then does not need to download them again. Check that your sync setup includes `.obsidian/plugins/offline-dictionary/`, since some sync plugins skip the configuration folder by default. A dictionary that arrives through sync is used from the next lookup, at most a minute later, with no further action.

## Licences of the data

The plugin's code is MIT licensed (see `LICENSE`). The dictionaries are separate works, each under its own licence. Each dictionary's licence and attribution are shown in the settings and at the bottom of its section. Wiktionary-derived dictionaries are normally under CC BY-SA, so credit and share-alike apply. The sentences of Tatoeba are under CC BY 2.0 FR: name the author of a sentence that you reuse. Those of Workplace Stack Exchange are under CC BY-SA 3.0 or 4.0, as marked on each: name the author, link the post and the licence, and share changed versions under the same licence. The texts of the GNU licences of GCIDE and FOLDOC are in [docs/licences](docs/licences). Read the licence line of each dictionary before you redistribute it.

## Limits

- A joined form (`selfloathing`) does not find a hyphenated entry (`self-loathing`). The lookup tries hyphens and spaces from the typed form only.
- For a one- or two-letter search, suggestions are ranked over part of a large dictionary, not over every match.
- Highlights are looked up only while the view is open. Popout windows use the same code but have not been checked in the real app.

## Development

```
npm install
npm run build    # Rust to WebAssembly, type check and esbuild, writes main.js
npm run lint     # ESLint with the Obsidian rules
npm test         # Vitest, for the pure modules
cargo test       # the search, the pack builder and the HTTP service
npm run sample-packs   # writes tiny sample dictionaries and a catalogue to /tmp/od-packs
```

The build needs stable Rust with the target `wasm32-unknown-unknown` and `wasm-bindgen-cli`, see [docs/sentence-search.md](docs/sentence-search.md). Run it once before the lint and the tests, which use the generated `src/phrases/wasm`.

Two TypeScript versions are installed on purpose: version 7 does the type check (`tsc`), version 6 serves ESLint, whose TypeScript parser cannot use 7 yet. The `overrides` in `package.json` let the lint plugins run on ESLint 10 and keep an old `minimatch` with security notices out; drop them when `eslint-plugin-obsidianmd` no longer needs them.

The pure modules (`src/pack`, `src/lookup`, `src/phrases`, `src/personal/note.ts`, `src/install/catalogue.ts`, `src/install/zip.ts`) do not import Obsidian and have unit tests. The release workflow (`.github/workflows/release.yml`) runs on a version tag such as `0.1.0`, checks it against `manifest.json`, and attaches `main.js`, `manifest.json` and `styles.css` to the release.
