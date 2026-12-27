// Builds the website into dist/web, with the pack beside it: node scripts/build-web.mjs <pack folder>
// Any static server can serve the result. Preview: npm run preview:web
import { cpSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { join } from "node:path";
import esbuild from "esbuild";

const pack = process.argv[2];
if (!pack) {
  console.error("usage: node scripts/build-web.mjs <pack folder>");
  process.exit(1);
}
const { id, version } = JSON.parse(readFileSync(join(pack, "manifest.json"), "utf8"));
const folder = `pack/${id}-${version}`;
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
  define: { PACK_FOLDER: JSON.stringify(folder), "import.meta.url": "undefined" },
  logLevel: "info",
});
for (const file of ["index.html", "style.css"]) cpSync(`web/${file}`, `${out}/${file}`);
cpSync("src/phrases/wasm/phrase_bg.wasm", `${out}/phrase.wasm`);
cpSync(pack, `${out}/${folder}`, { recursive: true });
