// Generates tiny sample dictionary packs and a local catalogue, for tests and the real-app check.
// Usage: node scripts/make-sample-pack.mjs <outDir> [baseUrl]
//   baseUrl is where the zips will be served (default http://127.0.0.1:8765/).
// Real dictionaries are built elsewhere. This script never reads them.
import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { gzipSync, zipSync } from "fflate";

const outDir = resolve(process.argv[2] ?? "/tmp/od-packs");
const baseUrl = (process.argv[3] ?? "http://127.0.0.1:8765/").replace(/\/?$/, "/");
const BLOCK_SIZE = 8;

const ent = (w, p, senses, extra = {}) => ({ w, p, s: senses.map((d) => (typeof d === "string" ? { d } : d)), ...extra });

const packs = [
  {
    id: "sample-wordnet-en",
    name: "Sample WordNet (English)",
    language: "en",
    languageName: "English",
    glossLanguage: "en",
    version: "2026-10-01",
    license: "Sample data, MIT",
    attribution: "Invented sample entries for testing.",
    records: [
      { k: "ice cream", e: [ent("ice cream", "noun", [{ d: "a frozen dessert made from cream and sugar", y: ["gelato"] }], { y: ["frozen custard"] })] },
      { k: "self-loathing", e: [ent("self-loathing", "noun", [{ d: "contempt for oneself", x: ["Her self-loathing kept her from trying."] }])] },
      { k: "in spite of", e: [ent("in spite of", "preposition", [{ d: "without being affected by; notwithstanding", t: ["formal"], x: ["He went out in spite of the rain."], y: ["despite", "notwithstanding"], a: ["because of"] }])] },
      {
        k: "run",
        e: [
          ent("run", "verb", [
            { d: "move fast on foot", y: ["sprint", "dash"], a: ["walk"] },
            { d: "operate or function" },
            { d: "manage or direct" },
            { d: "flow in a stream", t: ["literary"] },
            { d: "compete in a race" },
            { d: "continue for a period of time" },
            { d: "make a quick trip" },
          ]),
          ent("run", "noun", [{ d: "a period of running", y: ["jog"] }]),
        ],
      },
      { k: "ran", f: ["run"] },
      { k: "hold", e: [ent("hold", "verb", [{ d: "grasp or support with the hands", y: ["grip"] }])] },
      { k: "held", f: ["hold"] },
      { k: "dog", e: [ent("dog", "noun", [{ d: "a domesticated carnivorous mammal", y: ["canine"] }])] },
      { k: "help", e: [ent("help", "verb", [{ d: "give assistance to" }]), ent("help", "noun", [{ d: "assistance", y: ["aid"] }])] },
      { k: "hello", e: [ent("hello", "interjection", [{ d: "an expression of greeting" }])] },
      { k: "cafe", e: [ent("café", "noun", [{ d: "a small restaurant serving drinks and light food" }])] },
    ],
  },
  {
    id: "sample-wiktionary-en",
    name: "Sample Wiktionary (English)",
    language: "en",
    languageName: "English",
    glossLanguage: "en",
    version: "2026-10-02",
    license: "Sample data, CC BY-SA 4.0",
    attribution: "Invented sample entries for testing.",
    records: [
      { k: "ice cream", e: [ent("ice cream", "noun", [{ d: "a sweet frozen food, usually made with milk or cream" }], { i: "/ˈaɪs ˌkriːm/" })] },
      { k: "self-loathing", e: [ent("self-loathing", "noun", [{ d: "hatred of oneself" }])] },
      { k: "run", e: [ent("run", "verb", [{ d: "to move swiftly on foot" }], { i: "/rʌn/" })] },
      { k: "ran", f: ["run"] },
      { k: "dog", e: [ent("dog", "noun", [{ d: "a common pet that barks" }])] },
      { k: "dog's", f: ["dog"] },
      { k: "hello", e: [ent("hello", "interjection", [{ d: "a greeting" }])] },
    ],
  },
  {
    id: "sample-wiktionnaire-fr",
    name: "Sample Wiktionnaire (français)",
    language: "fr",
    languageName: "Français",
    glossLanguage: "fr",
    version: "2026-10-01",
    license: "Sample data, CC BY-SA 4.0",
    attribution: "Entrées d'exemple inventées pour les tests.",
    records: [
      { k: "chat", e: [ent("chat", "nom masculin", [{ d: "petit mammifère domestique à quatre pattes" }])] },
      { k: "chats", f: ["chat"] },
      { k: "chien", e: [ent("chien", "nom masculin", [{ d: "animal domestique de la famille des canidés" }])] },
    ],
  },
];

// Filler keys so every pack has several blocks, as real packs do.
function fillers(prefix, n) {
  return Array.from({ length: n }, (_, i) => ({ k: `${prefix}${String(i).padStart(3, "0")}`, e: [ent(`${prefix}${String(i).padStart(3, "0")}`, "noun", [{ d: `filler entry ${i}` }])] }));
}

mkdirSync(outDir, { recursive: true });
const catalogue = { format: 1, packs: [] };
const enc = new TextEncoder();

for (const pack of packs) {
  const records = [...pack.records, ...fillers(pack.id.slice(0, 2) + "x", 40)].sort((a, b) => (a.k < b.k ? -1 : a.k > b.k ? 1 : 0));
  const files = {};
  const blocks = [];
  let blockBytes = 0;
  for (let start = 0, n = 0; start < records.length; start += BLOCK_SIZE, n++) {
    const slice = records.slice(start, start + BLOCK_SIZE);
    const file = `b${String(n).padStart(4, "0")}.json.gz`;
    const gz = gzipSync(enc.encode(JSON.stringify(slice)));
    files[file] = gz;
    blockBytes += gz.length;
    blocks.push({ file, first: slice[0].k });
  }
  const manifest = {
    format: 1,
    id: pack.id,
    name: pack.name,
    language: pack.language,
    languageName: pack.languageName,
    glossLanguage: pack.glossLanguage,
    version: pack.version,
    license: pack.license,
    attribution: pack.attribution,
    sourceUrl: "https://example.invalid/sample",
    entryCount: records.length,
    bytes: blockBytes,
    blocks,
  };
  const zipInput = { "manifest.json": enc.encode(JSON.stringify(manifest, null, 2)), ...files };
  const zip = zipSync(zipInput, { level: 6 });
  const zipPath = join(outDir, `${pack.id}.zip`);
  writeFileSync(zipPath, zip);
  const sha256 = createHash("sha256").update(zip).digest("hex");
  const fields = { ...manifest, blocks: undefined };
  catalogue.packs.push({ ...fields, url: `${baseUrl}${pack.id}.zip`, zipBytes: zip.length, sha256 });
  console.log(`${pack.id}: ${records.length} keys, ${blocks.length} blocks, ${zip.length} bytes`);
}

writeFileSync(join(outDir, "catalog.json"), JSON.stringify(catalogue, null, 2));
console.log(`wrote ${join(outDir, "catalog.json")} (serve ${outDir} at ${baseUrl})`);
