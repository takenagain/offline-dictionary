// Builds the website into dist/web, with its packs beside it: node scripts/build-web.mjs <pack folder>...
// The first pack is always searched. Each other one gets a box that visitors can tick.
// Any static server can serve the result. Preview: npm run preview:web
import { cpSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { join } from "node:path";
import esbuild from "esbuild";

const folders = process.argv.slice(2);
if (folders.length === 0) {
  console.error("usage: node scripts/build-web.mjs <pack folder>...");
  process.exit(1);
}
const packs = folders.map((from) => {
  const { id, name, version } = JSON.parse(readFileSync(join(from, "manifest.json"), "utf8"));
  return { from, id, name, folder: `pack/${id}-${version}` };
});
const out = "dist/web";

rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
await esbuild.build({
  entryPoints: ["web/app.ts"],
  bundle: true,
  minify: true,
  format: "esm",
  target: "es2020",
  outfile: `${out}/app.js`,
  define: { PACKS: JSON.stringify(packs.map(({ id, name, folder }) => ({ id, name, folder }))), "import.meta.url": "undefined" },
  logLevel: "info",
});
for (const file of ["index.html", "style.css"]) cpSync(`web/${file}`, `${out}/${file}`);
cpSync("src/phrases/wasm/phrase_bg.wasm", `${out}/phrase.wasm`);
for (const { from, folder } of packs) cpSync(from, `${out}/${folder}`, { recursive: true });
