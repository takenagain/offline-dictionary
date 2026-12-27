// Builds the phrase packs: node tools/phrases/build-pack.mjs [base URL of the downloads]
//
// Downloads the sources into data/ unless they are there, and writes to dist/phrases/:
//   tatoeba-en/, workplace-se/    the packs as folders, for the website and the HTTP service
//   <id>-<version>.zip            the same files, for the plugin
//   phrases.json                  the list that the plugin reads, with the checksums of the zips
// Keep the two Tatoeba files of a published pack: Tatoeba replaces them every Saturday.
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { createReadStream, createWriteStream, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, statSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { zipSync } from "fflate";

const TATOEBA = "https://downloads.tatoeba.org/exports/per_language/eng/";
// The last dump that Stack Exchange itself put there. It needs no login and no agreement beyond the licences of the posts.
const WORKPLACE = "https://archive.org/download/stackexchange/workplace.stackexchange.com.7z";
const WORKPLACE_SHA256 = "e18b35727a8ef63b9775a5159d6043eb0b8193f20e69fad4514451cf0b4fec00";
const baseUrl = (process.argv[2] ?? "https://github.com/takenagain/offline-dictionary/releases/download/dictionaries").replace(/\/?$/, "/");
const out = "dist/phrases";
const temp = mkdtempSync(join(tmpdir(), "phrases-"));
const run = (cmd, args) => execFileSync(cmd, args, { stdio: "inherit" });

// Gives the path, the checksum and the day on which the source made the file, which is the version of the pack.
async function source(url) {
  const path = `data/${url.split("/").at(-1)}`;
  if (!existsSync(path)) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${response.url}: ${response.status}`);
    await pipeline(Readable.fromWeb(response.body), createWriteStream(`${path}.part`));
    const date = new Date(response.headers.get("last-modified"));
    utimesSync(`${path}.part`, date, date);
    renameSync(`${path}.part`, path);
  }
  const hash = createHash("sha256");
  await pipeline(createReadStream(path), hash);
  const sha256 = hash.digest("hex");
  console.log(`${path}  sha256 ${sha256}`);
  return { path, sha256, version: statSync(path).mtime.toISOString().slice(0, 10) };
}

function unpackTsv({ path }) {
  const tsv = join(temp, path.split("/").at(-1).replace(".bz2", ""));
  writeFileSync(tsv, execFileSync("bunzip2", ["-c", path], { maxBuffer: 2 ** 30 }));
  return tsv;
}

function build(kind, inputs, id, version) {
  run("cargo", ["run", "--release", "--locked", "--quiet", "-p", "phrase-build", "--", kind, ...inputs, version, `${out}/${id}`]);
}

// Writes the zip and gives its entry for phrases.json.
function pack(id, sourceUrl) {
  const folder = `${out}/${id}`;
  const files = Object.fromEntries(readdirSync(folder).sort().map((name) => [name, new Uint8Array(readFileSync(`${folder}/${name}`))]));
  // The files are compressed already. A fixed date keeps the zip the same for the same input.
  const zip = zipSync(files, { level: 0, mtime: new Date(1980, 0, 1, 12) });
  const m = JSON.parse(readFileSync(`${folder}/manifest.json`, "utf8"));
  const zipName = `${id}-${m.version}.zip`;
  writeFileSync(`${out}/${zipName}`, zip);
  const sha256 = createHash("sha256").update(zip).digest("hex");
  console.log(`${out}/${zipName}  ${(zip.length / 1e6).toFixed(1)} MB  sha256 ${sha256}`);
  return {
    id: m.id, name: m.name, language: "en", languageName: "English", version: m.version, license: m.license, attribution: m.attribution,
    sourceUrl, entryCount: m.sentences, bytes: m.bytes, url: `${baseUrl}${zipName}`, zipBytes: zip.length, sha256,
  };
}

try {
  mkdirSync("data", { recursive: true });
  const [sentences, languages, workplace] = await Promise.all(
    [`${TATOEBA}eng_sentences_detailed.tsv.bz2`, `${TATOEBA}eng_user_languages.tsv.bz2`, WORKPLACE].map(source),
  );
  if (workplace.sha256 !== WORKPLACE_SHA256) throw new Error(`${workplace.path} is not the dump that this pack was made from`);
  rmSync(out, { recursive: true, force: true });
  mkdirSync(out, { recursive: true });

  build("tatoeba", [sentences, languages].map(unpackTsv), "tatoeba-en", sentences.version);
  run("bsdtar", ["-xf", workplace.path, "-C", temp, "Posts.xml", "Users.xml"]);
  const posts = join(temp, "posts.tsv");
  run("python3", ["-I", "tools/phrases/workplace.py", temp, posts]);
  // The Tatoeba pack goes in too: its sentences stay out of this one.
  build("workplace", [posts, `${out}/tatoeba-en`], "workplace-se", workplace.version);

  const packs = [pack("tatoeba-en", "https://tatoeba.org/"), pack("workplace-se", "https://workplace.stackexchange.com/")];
  writeFileSync(`${out}/phrases.json`, JSON.stringify({ format: 1, packs }, null, 2));
} finally {
  rmSync(temp, { recursive: true });
}
