// Compiles crates/phrase-wasm and writes the WASM file with its JavaScript glue to src/phrases/wasm/.
import { execFileSync } from "node:child_process";
import { readFileSync, rmSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const run = (cmd, args) => execFileSync(cmd, args, { cwd: root, stdio: "inherit" });

// The wasm-bindgen program must be the version of the crate in Cargo.lock.
const want = /name = "wasm-bindgen"\nversion = "([^"]+)"/.exec(readFileSync(`${root}/Cargo.lock`, "utf8"))?.[1];
let have = "none";
try {
  have = execFileSync("wasm-bindgen", ["--version"], { encoding: "utf8" }).trim().split(" ")[1];
} catch {
  // Not installed: the message below says how to get it.
}
if (want !== have) {
  console.error(`wasm-bindgen is ${have}, but Cargo.lock needs ${want}:\n  cargo install wasm-bindgen-cli --version ${want} --locked`);
  process.exit(1);
}

// Its own target folder, so it can run at the same time as a native build.
const target = "wasm32-unknown-unknown";
run("cargo", ["build", "--release", "--locked", "--target", target, "--target-dir", "target/wasm", "-p", "phrase-wasm"]);
const out = "src/phrases/wasm";
rmSync(`${root}/${out}`, { recursive: true, force: true });
run("wasm-bindgen", [
  "--target", "web", "--out-dir", out, "--out-name", "phrase", "--remove-name-section", "--remove-producers-section",
  `target/wasm/${target}/release/phrase_wasm.wasm`,
]);
// Describes the exports of the WASM file. Here esbuild loads that file as bytes, see src/phrases/wasm.d.ts.
rmSync(`${root}/${out}/phrase_bg.wasm.d.ts`);
