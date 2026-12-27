// Builds the phrase pack from the Tatoeba export: node tools/phrases/build-pack.mjs [base URL of the downloads]
//
// Downloads the two English exports into data/ unless they are there, and writes to dist/phrases/:
//   tatoeba-en/                   the pack as a folder, for the website and the HTTP service
//   tatoeba-en-<version>.zip      the same files, for the plugin
//   phrases.json                  the list that the plugin reads, with the checksum of the zip
// Keep the two exports of a published pack: Tatoeba replaces them every Saturday.
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { createWriteStream, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync, writeFileSync } from "node:fs";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { zipSync } from "fflate";

const EXPORTS = "https://downloads.tatoeba.org/exports/per_language/eng/";
const baseUrl = (process.argv[2] ?? "https://github.com/takenagain/offline-dictionary/releases/download/dictionaries").replace(/\/?$/, "/");
const out = "dist/phrases";
mkdirSync("data", { recursive: true });

async function fetchExport(name) {
  const path = `data/${name}.tsv.bz2`;
  if (!existsSync(path)) {
    const response = await fetch(`${EXPORTS}${name}.tsv.bz2`);
    if (!response.ok) throw new Error(`${response.url}: ${response.status}`);
    await pipeline(Readable.fromWeb(response.body), createWriteStream(`${path}.part`));
    const date = new Date(response.headers.get("last-modified"));
    utimesSync(`${path}.part`, date, date);
    renameSync(`${path}.part`, path);
  }
  const tsv = `${out}/${name}.tsv`;
  writeFileSync(tsv, execFileSync("bunzip2", ["-c", path], { maxBuffer: 2 ** 30 }));
  console.log(`${path}  sha256 ${createHash("sha256").update(readFileSync(path)).digest("hex")}`);
  return tsv;
}

rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
const inputs = await Promise.all(["eng_sentences_detailed", "eng_user_languages"].map(fetchExport));
// The version is the day on which Tatoeba made the export.
const version = statSync("data/eng_sentences_detailed.tsv.bz2").mtime.toISOString().slice(0, 10);
const folder = `${out}/tatoeba-en`;
execFileSync("cargo", ["run", "--release", "--locked", "-p", "phrase-build", "--", ...inputs, version, folder], { stdio: "inherit" });
for (const path of inputs) rmSync(path);

const files = Object.fromEntries(readdirSync(folder).sort().map((name) => [name, new Uint8Array(readFileSync(`${folder}/${name}`))]));
// The files are compressed already. A fixed date keeps the zip the same for the same input.
const zip = zipSync(files, { level: 0, mtime: new Date(1980, 0, 1, 12) });
const zipName = `tatoeba-en-${version}.zip`;
writeFileSync(`${out}/${zipName}`, zip);
const m = JSON.parse(readFileSync(`${folder}/manifest.json`, "utf8"));
const entry = {
  id: m.id, name: m.name, language: "en", languageName: "English", version, license: m.license, attribution: m.attribution,
  sourceUrl: "https://tatoeba.org/", entryCount: m.sentences, bytes: m.bytes,
  url: `${baseUrl}${zipName}`, zipBytes: zip.length, sha256: createHash("sha256").update(zip).digest("hex"),
};
writeFileSync(`${out}/phrases.json`, JSON.stringify({ format: 1, packs: [entry] }, null, 2));
console.log(`${out}/${zipName}  ${(zip.length / 1e6).toFixed(1)} MB  sha256 ${entry.sha256}`);
