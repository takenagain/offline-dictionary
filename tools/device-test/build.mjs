// Makes a test vault with the built plugin, the real phrase packs, a sample dictionary and the test plugin.
//
//   npm run build && npm run build:phrases
//   cargo run --release -p phrase-http -- dist/phrases/tatoeba-en dist/phrases/workplace-se &
//   node tools/device-test/build.mjs [http://127.0.0.1:8973]
//
// The answers that the devices must give come from the running service. Writes dist/device-test/ and a zip of it.
import { execFileSync } from "node:child_process";
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";

const service = process.argv[2] ?? "http://127.0.0.1:8973";
const out = "dist/device-test";
const vault = `${out}/Phrase test vault`;
const plugins = `${vault}/.obsidian/plugins`;

const expected = [];
const questions = JSON.parse(readFileSync("tools/device-test/questions.json", "utf8"));
for (const [pack, list] of Object.entries(questions)) {
  for (const question of list) {
    const [q, limit, offset] = question;
    const ask = () => fetch(`${service}/v1/search?${new URLSearchParams({ q, limit, offset, pack })}`);
    let response = await ask();
    while (response.status === 429) {
      await new Promise((resolve) => setTimeout(resolve, 1000));
      response = await ask();
    }
    if (response.status !== 200 && response.status !== 400) throw new Error(`${q}: ${response.status}`);
    expected.push({ pack, question, answer: await response.text() });
  }
}

rmSync(out, { recursive: true, force: true });
mkdirSync(`${plugins}/offline-dictionary/dictionaries/sample-wordnet-en`, { recursive: true });
for (const file of ["main.js", "manifest.json", "styles.css"]) cpSync(file, `${plugins}/offline-dictionary/${file}`);
for (const pack of Object.keys(questions)) {
  const { version } = JSON.parse(readFileSync(`dist/phrases/${pack}/manifest.json`, "utf8"));
  cpSync(`dist/phrases/${pack}`, `${plugins}/offline-dictionary/phrases/${pack}/${version}`, { recursive: true });
}
execFileSync("node", ["scripts/make-sample-pack.mjs", `${out}/samples`]);
execFileSync("unzip", ["-q", `${out}/samples/sample-wordnet-en.zip`, "-d", `${plugins}/offline-dictionary/dictionaries/sample-wordnet-en`]);
rmSync(`${out}/samples`, { recursive: true });
cpSync("tools/device-test/plugin", `${plugins}/phrase-device-test`, { recursive: true });
writeFileSync(`${plugins}/phrase-device-test/expected.json`, JSON.stringify(expected));
writeFileSync(`${vault}/.obsidian/community-plugins.json`, JSON.stringify(["offline-dictionary", "phrase-device-test"]));
cpSync("tools/device-test/Start here.md", `${vault}/Start here.md`);
execFileSync("zip", ["-qr", "-0", "phrase-test-vault.zip", "Phrase test vault"], { cwd: out });
console.log(`${vault} and phrase-test-vault.zip, ${expected.length} questions`);
