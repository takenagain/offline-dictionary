import type { DataAdapter } from "obsidian";
import { compareVersions } from "../install/catalogue";
import { parsePhraseManifest, type PhraseManifest, type PhraseSource } from "./format";
import { PhrasePack, type PhraseAnswer } from "./pack";
import type { PhraseZip } from "./zip";

const IDLE_MS = 30_000;
// Between searches. WebAssembly memory never shrinks, so this stays small on every device.
const CACHE_BYTES = 2 * 1024 * 1024;

export type PhraseStatus = "absent" | "incomplete" | "ready";

// One phrase pack, under <plugin folder>/phrases/<id>/<version>/. Dictionaries and other phrase packs never depend on it.
// A version counts once its manifest and all of its files are there. The newest one that counts is used, so an
// update that is interrupted, or still on its way through sync, leaves the version before it in use.
export class PhraseStore {
  status: PhraseStatus = "absent";
  manifest: PhraseManifest | undefined;
  private folder: string | undefined;
  private opened: Promise<PhrasePack> | undefined;
  private idle: ReturnType<typeof setTimeout> | undefined;

  constructor(
    readonly source: PhraseSource,
    private readonly adapter: DataAdapter,
    private readonly pluginDir: string,
    private readonly wasm: Uint8Array<ArrayBuffer>,
  ) {}

  get root(): string {
    return `${this.pluginDir}/phrases/${this.source.id}`;
  }

  async scan(): Promise<void> {
    let status: PhraseStatus = "absent";
    let found: { folder: string; manifest: PhraseManifest } | undefined;
    for (const folder of await this.versionFolders()) {
      const state = await this.inspect(folder);
      if (state === "incomplete") status = "incomplete";
      if (typeof state === "object") {
        found = { folder, manifest: state };
        status = "ready";
        break;
      }
    }
    // The same version can be installed again with other files.
    if (found?.folder !== this.folder || JSON.stringify(found?.manifest) !== JSON.stringify(this.manifest)) this.close();
    this.status = status;
    this.folder = found?.folder;
    this.manifest = found?.manifest;
  }

  // Throws NoWebAssemblyError when this device cannot search, and another error when a file is missing or damaged.
  async search(query: string, limit: number, offset: number): Promise<PhraseAnswer> {
    const folder = this.folder;
    if (folder === undefined) throw new Error("no complete phrase pack is installed");
    clearTimeout(this.idle);
    this.opened ??= PhrasePack.open(this.wasm, (name) => this.read(`${folder}/${name}`), CACHE_BYTES);
    const opened = this.opened;
    try {
      return await (await opened).search(query, limit, offset);
    } catch (err) {
      // Start afresh next time: sync may have brought the right files by then.
      if (this.opened === opened) this.close();
      throw err;
    } finally {
      if (this.opened === opened) {
        clearTimeout(this.idle);
        this.idle = setTimeout(() => void opened.then((pack) => pack.clear()), IDLE_MS);
      }
    }
  }

  // Checks every file, then writes the blocks, then the manifest, and only then removes other versions. When it stops
  // halfway the version in use stays in use, and the next try writes only what is missing.
  async install(zip: PhraseZip): Promise<void> {
    const { id, version, blocks } = zip.manifest;
    if (id !== this.source.id) throw new Error(`this is not a pack of ${this.source.name}`);
    const pack = await PhrasePack.open(this.wasm, async (name) => zip.read(name), 0);
    try {
      for (const [i, name] of blocks.entries()) {
        pack.check(name, zip.read(name));
        // Let the interface draw now and then.
        if (i % 16 === 15) await new Promise((resolve) => setTimeout(resolve, 0));
      }
    } finally {
      pack.close();
    }

    const folder = `${this.root}/${version}`;
    for (const path of [`${this.pluginDir}/phrases`, this.root, folder]) {
      if (!(await this.adapter.exists(path))) await this.adapter.mkdir(path);
    }
    for (const name of [...blocks, "manifest.json"]) {
      const bytes = zip.read(name);
      const path = `${folder}/${name}`;
      if ((await this.adapter.exists(path)) && sameBytes(await this.read(path), bytes)) continue;
      await this.adapter.writeBinary(path, bytes.slice().buffer);
    }
    for (const other of await this.versionFolders()) {
      if (other !== folder) await this.adapter.rmdir(other, true);
    }
    await this.scan();
  }

  async remove(): Promise<void> {
    this.close();
    if (await this.adapter.exists(this.root)) await this.adapter.rmdir(this.root, true);
    await this.scan();
  }

  close(): void {
    clearTimeout(this.idle);
    void this.opened?.then((pack) => pack.close(), () => undefined);
    this.opened = undefined;
  }

  // Newest first.
  private async versionFolders(): Promise<string[]> {
    if (!(await this.adapter.exists(this.root))) return [];
    return (await this.adapter.list(this.root)).folders.sort((a, b) => compareVersions(basename(b), basename(a)));
  }

  private async inspect(folder: string): Promise<PhraseManifest | "incomplete" | "absent"> {
    const files = new Set((await this.adapter.list(folder)).files.map(basename));
    if (!files.has("manifest.json")) return "absent";
    try {
      const manifest = parsePhraseManifest(await this.read(`${folder}/manifest.json`));
      return manifest.id === this.source.id && manifest.version === basename(folder) && manifest.blocks.every((name) => files.has(name)) ? manifest : "incomplete";
    } catch {
      return "incomplete";
    }
  }

  private async read(path: string): Promise<Uint8Array> {
    return new Uint8Array(await this.adapter.readBinary(path));
  }
}

function basename(path: string): string {
  return path.slice(path.lastIndexOf("/") + 1);
}

function sameBytes(a: Uint8Array, b: Uint8Array): boolean {
  return a.length === b.length && a.every((byte, i) => byte === b[i]);
}
