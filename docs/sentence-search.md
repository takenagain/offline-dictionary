# Sentence search: build, install, run and roll back

One Rust search serves three places: the plugin, a website and an HTTP service. All three read the pack described in [phrase-pack-format.md](phrase-pack-format.md).

| Part | Where |
|---|---|
| Search, without files or network | `crates/phrase-core` |
| The same search as WebAssembly | `crates/phrase-wasm` |
| Pack builder | `crates/phrase-build`, `tools/phrases/build-pack.mjs` |
| HTTP service | `crates/phrase-http` |
| Plugin side: storage, install, view | `src/phrases`, `src/view.ts`, `src/settings.ts` |
| Website | `web` |

## Build

Needs Node 24, stable Rust with the target `wasm32-unknown-unknown`, and `wasm-bindgen-cli` in the version of `Cargo.lock` (`npm run build:wasm` names it when it is missing).

```
npm ci
npm run build            # the plugin: main.js, with the WebAssembly inside
npm run build:phrases    # the pack, from the Tatoeba export: dist/phrases/
npm run build:web        # the website with its pack: dist/web/
cargo build --release -p phrase-http
```

`build:phrases` downloads two files from Tatoeba into `data/` when they are not there. Tatoeba replaces them every Saturday, so keep the two files of every pack that you publish. The same files always give the same pack.

## Try it on this computer

```
npm run preview:web                                          # http://127.0.0.1:4180
target/release/phrase-http dist/phrases/tatoeba-en           # http://127.0.0.1:8973
curl 'http://127.0.0.1:8973/v1/search?q=enjoy+your+time+off'
```

For the plugin, `node tools/device-test/build.mjs` makes a complete test vault (see *Test on a phone or tablet*). Open it with **Open folder as vault**.

## Install in a vault

1. Copy `main.js`, `manifest.json` and `styles.css` into `.obsidian/plugins/offline-dictionary/`. Leave `data.json` and `dictionaries/` as they are.
2. Turn the plugin off and on in **Settings → Community plugins**.
3. In **Settings → Offline Dictionary → Example sentences**, press **Choose zip** and pick `dist/phrases/tatoeba-en-<version>.zip`. Once the pack is published, **Check for updates** and **Install** do the same.

Install the pack on one computer and let sync carry it to the other devices. It is 44 MB in 414 files. A device uses it when all of its files have arrived, and says "Still syncing or incomplete" before that. Dictionaries work the whole time.

Installing checks every file before it writes any. The manifest is written last, and the version in use is removed only after the new one is complete. An install that stops halfway can be started again and writes only what is missing.

## Roll back

1. Put `main.js`, `manifest.json` and `styles.css` of version 0.1.2 back ([release 0.1.2](https://github.com/takenagain/offline-dictionary/releases/tag/0.1.2)), and turn the plugin off and on.
2. Version 0.1.2 ignores the folder `phrases/`. To free the space, delete `.obsidian/plugins/offline-dictionary/phrases/`, or press **Remove** under **Example sentences** before step 1.

Version 0.2.0 does not change `data.json`, the dictionaries or the personal dictionary note, so nothing needs converting in either direction. To keep the new version without the sentences, press **Remove**.

## Run the HTTP service

```
phrase-http <pack folder> [--listen 127.0.0.1:8973] [--behind-proxy]
```

- `GET /v1/search?q=<phrase>&limit=<1-50>&offset=<n>` answers `{ total, hits: [{ id, author, text, range, source }], credit }`. `range` is the start and end of the match in UTF-16 units, as JavaScript counts. `limit` is 10 when it is left out.
- `GET /health` answers `ok`.
- A phrase that cannot be searched gives 400 with `{ "error": "…" }`.

The service checks the whole pack when it starts and refuses a damaged one.

| Limit | Value | Answer beyond it |
|---|---|---|
| Requests of one client | 10 a second, 30 at once | 429 with `Retry-After` |
| Searches at the same time | 4, with 32 more waiting | 503 with `Retry-After` |

Before it faces the internet:

- Leave it on `127.0.0.1` and put a proxy with TLS in front, with its own limits for connections and slow clients.
- Start it with `--behind-proxy`, or all visitors count as one client. The service then takes the last address in `X-Forwarded-For`, so the proxy has to add the visitor's address there, and nobody may reach the service around the proxy.
- The limits are kept in memory. Two copies of the service have two sets of limits.
- It sends no CORS headers, so web pages of other sites cannot read its answers.
- Show `author`, `source` and `credit` wherever you show a sentence. The licence asks for it.

To change the pack, start the service again with the new folder. To go back, start it with the old one.

## Host the website

`dist/web/` is a complete static site. The search runs in the visitor's browser, and the pack is on the same origin.

- `pack/<id>-<version>/` never changes, so it can have `Cache-Control: public, max-age=31536000, immutable`. Serve `index.html`, `app.js`, `style.css` and `phrase.wasm` with `Cache-Control: no-cache`.
- When you publish a new pack, keep the folder of the one before it for a day, for pages that are still open.
- The page has a content security policy that allows only its own origin. Send the same policy as a header, with `frame-ancestors 'none'`, if your host can.

To go back, publish the previous `dist/web/`.

## Publish the pack

Upload the zip to the release `dictionaries` first, and `phrases.json` last, so that the list never names a file that is missing:

```
gh release upload dictionaries dist/phrases/tatoeba-en-<version>.zip
gh release upload dictionaries dist/phrases/phrases.json --clobber
```

`phrases.json` is separate from `catalog.json` because version 0.1.2 would offer the pack as a dictionary. The plugin works as before while `phrases.json` does not exist.

## Checks

```
npm run build && npm run lint && npm test && cargo test --locked
```

With the service running on the real pack:

```
bunzip2 -k data/*.bz2
python3 -I tools/phrases/check_answers.py data/eng_sentences_detailed.tsv data/eng_user_languages.tsv http://127.0.0.1:8973
```

This compares the service with a plain text search of the export that shares no code with it.

## Test on a phone or tablet

```
npm run build && npm run build:phrases
target/release/phrase-http dist/phrases/tatoeba-en &
node tools/device-test/build.mjs
```

This writes `dist/device-test/phrase-test-vault.zip`: a vault with the plugin, the real pack, a sample dictionary and a command that runs the test. The note `Start here` in the vault has the steps. The answers that a device must give come from the HTTP service, so a pass also proves that both give the same answers.

`tools/device-test/webkit` runs the same plugin file in the web engine of iPhone and iPad on a Mac, also with Lockdown Mode. It does not replace a device: memory limits, storage and the app itself differ.

```
swiftc -O tools/device-test/webkit/main.swift -o dist/webkit-test
dist/webkit-test tools/device-test/webkit/page.html "dist/device-test/Phrase test vault"
dist/webkit-test tools/device-test/webkit/page.html "dist/device-test/Phrase test vault" lockdown
```
