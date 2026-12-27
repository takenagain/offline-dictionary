import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { zipSync } from "fflate";
import type { DataAdapter } from "obsidian";

export const phraseWasm = new Uint8Array(readFileSync("src/phrases/wasm/phrase_bg.wasm"));

type Files = Record<string, Uint8Array>;

// Small packs from the real builder. The sentences are invented.
export function buildPhrasePack(version: string, extra: string[] = []): Files {
  const texts = ["Enjoy your time off.", "Did you enjoy your time off?", "They hope that you enjoy your.", ...extra];
  const sentences = texts.map((t, i) => `${i + 1}\teng\t${t}\tann\t\\N\t\\N\n`).join("");
  return build("tatoeba", version, { "s.tsv": sentences, "u.tsv": "eng\t5\tann\t\n" });
}

// Has one sentence of its own, and one that the given Tatoeba pack has too.
export function buildWorkplacePack(version: string, tatoeba: Files): Files {
  const posts = "7\tMay I ask for time off before the project ends?\tCat\t70\tCC BY-SA 3.0\n9\tEnjoy your time off!\tDan\t80\tCC BY-SA 4.0\n";
  return build("workplace", version, { "posts.tsv": posts, tatoeba });
}

function build(kind: string, version: string, inputs: Record<string, string | Files>): Files {
  const dir = mkdtempSync(join(tmpdir(), "phrase-pack-"));
  try {
    for (const [name, content] of Object.entries(inputs)) {
      if (typeof content === "string") {
        writeFileSync(join(dir, name), content);
      } else {
        mkdirSync(join(dir, name));
        for (const [file, bytes] of Object.entries(content)) writeFileSync(join(dir, name, file), bytes);
      }
    }
    const args = [kind, ...Object.keys(inputs).map((name) => join(dir, name)), version, join(dir, "pack")];
    execFileSync("cargo", ["run", "--quiet", "--locked", "--release", "-p", "phrase-build", "--", ...args]);
    return Object.fromEntries(
      readdirSync(join(dir, "pack")).map((name) => [name, new Uint8Array(readFileSync(join(dir, "pack", name)))]),
    );
  } finally {
    rmSync(dir, { recursive: true });
  }
}

export function zipOf(files: Record<string, Uint8Array>): Uint8Array {
  return zipSync(files, { level: 0 });
}

// The part of Obsidian's vault adapter that the plugin uses, in memory.
export class MemoryAdapter {
  readonly files = new Map<string, Uint8Array>();
  readonly folders = new Set<string>();
  writes = 0;
  // When set, that many writes work and the next one fails, like a full disk.
  writesLeft = Infinity;

  async exists(path: string): Promise<boolean> {
    return this.files.has(path) || this.folders.has(path);
  }

  async list(path: string): Promise<{ files: string[]; folders: string[] }> {
    const inside = (p: string): boolean => p.startsWith(`${path}/`) && !p.slice(path.length + 1).includes("/");
    return { files: [...this.files.keys()].filter(inside), folders: [...this.folders].filter(inside) };
  }

  async readBinary(path: string): Promise<ArrayBuffer> {
    const bytes = this.files.get(path);
    if (!bytes) throw new Error(`ENOENT: ${path}`);
    return bytes.slice().buffer;
  }

  async writeBinary(path: string, data: ArrayBuffer): Promise<void> {
    if (this.writesLeft-- <= 0) throw new Error("ENOSPC");
    this.writes++;
    this.files.set(path, new Uint8Array(data.slice(0)));
  }

  async mkdir(path: string): Promise<void> {
    this.folders.add(path);
  }

  async rmdir(path: string): Promise<void> {
    for (const p of [...this.files.keys()]) if (p.startsWith(`${path}/`)) this.files.delete(p);
    for (const p of [...this.folders]) if (p === path || p.startsWith(`${path}/`)) this.folders.delete(p);
  }

  asDataAdapter(): DataAdapter {
    return this as unknown as DataAdapter;
  }
}
