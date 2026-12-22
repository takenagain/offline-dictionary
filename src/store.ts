import type { DataAdapter } from "obsidian";
import { Pack } from "./pack/pack";
import { LruCache } from "./pack/lru";
import { PackRecord, validateManifest, type PackManifest } from "./pack/format";
import type { CheckedPack } from "./install/zip";

// Reads and writes packs under <plugin dir>/dictionaries/<packId>/ through the vault adapter.
export class PackStore {
  private readonly signatures = new Map<string, string>();

  constructor(
    private readonly adapter: DataAdapter,
    private readonly pluginDir: string,
    readonly cache: LruCache<string, Promise<PackRecord[]>>,
  ) {}

  get root(): string {
    return `${this.pluginDir}/dictionaries`;
  }

  dirFor(id: string): string {
    return `${this.root}/${id}`;
  }

  // Reads manifests only. A folder without a valid manifest is not an installed pack yet.
  async scan(): Promise<Map<string, Pack>> {
    const packs = new Map<string, Pack>();
    if (!(await this.adapter.exists(this.root))) return packs;
    const listed = await this.adapter.list(this.root);
    for (const folder of listed.folders) {
      const id = basename(folder);
      const manifest = await this.readManifest(folder, id);
      if (!manifest) continue;
      const signature = JSON.stringify(manifest);
      if (this.signatures.get(id) !== signature) {
        this.cache.deleteMatching((key) => key.startsWith(`${id}\u0000`));
        this.signatures.set(id, signature);
      }
      packs.set(id, new Pack(manifest, (file) => this.readBlock(folder, file), this.cache));
    }
    return packs;
  }

  // Blocks first, manifest last: a pack without its manifest is never treated as installed.
  async install(checked: CheckedPack): Promise<void> {
    const id = checked.manifest.id;
    const dir = this.dirFor(id);
    await this.ensureFolder(this.root);
    await this.ensureFolder(dir);
    const manifestPath = `${dir}/manifest.json`;
    if (await this.adapter.exists(manifestPath)) await this.adapter.remove(manifestPath);

    const wanted = new Set(checked.manifest.blocks.map((b) => b.file));
    const listed = await this.adapter.list(dir);
    for (const file of listed.files) {
      const name = basename(file);
      if (name !== "manifest.json" && !wanted.has(name)) await this.adapter.remove(file);
    }
    for (const block of checked.manifest.blocks) {
      const bytes = checked.files.get(block.file);
      if (!bytes) throw new Error(`missing block ${block.file}`);
      await this.adapter.writeBinary(`${dir}/${block.file}`, toArrayBuffer(bytes));
    }
    await this.adapter.write(manifestPath, JSON.stringify(checked.manifest, null, 2));
    this.cache.deleteMatching((key) => key.startsWith(`${id}\u0000`));
    this.signatures.delete(id);
  }

  async remove(id: string): Promise<void> {
    const dir = this.dirFor(id);
    if (await this.adapter.exists(`${dir}/manifest.json`)) await this.adapter.remove(`${dir}/manifest.json`);
    if (await this.adapter.exists(dir)) await this.adapter.rmdir(dir, true);
    this.cache.deleteMatching((key) => key.startsWith(`${id}\u0000`));
    this.signatures.delete(id);
  }

  private async readManifest(folder: string, id: string): Promise<PackManifest | undefined> {
    const path = `${folder}/manifest.json`;
    if (!(await this.adapter.exists(path))) return undefined;
    try {
      const manifest = validateManifest(JSON.parse(await this.adapter.read(path)));
      return manifest.id === id ? manifest : undefined;
    } catch {
      return undefined;
    }
  }

  private async readBlock(folder: string, file: string): Promise<Uint8Array> {
    return new Uint8Array(await this.adapter.readBinary(`${folder}/${file}`));
  }

  private async ensureFolder(path: string): Promise<void> {
    if (!(await this.adapter.exists(path))) await this.adapter.mkdir(path);
  }
}

function basename(path: string): string {
  return path.slice(path.lastIndexOf("/") + 1);
}

function toArrayBuffer(bytes: Uint8Array): ArrayBuffer {
  return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
}
