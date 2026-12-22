import { gunzipSync } from "fflate";
import { decodeBlockJson, type PackManifest, type PackRecord } from "./format";
import type { LruCache } from "./lru";

// Thrown when a block is missing, unreadable or not valid JSON (usually: sync still running).
export class PackIncompleteError extends Error {
  constructor(
    readonly packId: string,
    readonly file: string,
    readonly reason?: unknown,
  ) {
    super(`block ${file} of ${packId} is missing or damaged`);
  }
}

export type BlockLoader = (file: string) => Promise<Uint8Array>;

export function decodeBlock(gz: Uint8Array): PackRecord[] {
  return decodeBlockJson(new TextDecoder().decode(gunzipSync(gz)));
}

// One installed pack. Startup needs only the manifest; blocks load when a lookup or prefix search needs them.
export class Pack {
  constructor(
    readonly manifest: PackManifest,
    private readonly loader: BlockLoader,
    private readonly cache: LruCache<string, Promise<PackRecord[]>>,
  ) {}

  get id(): string {
    return this.manifest.id;
  }

  async getRecord(key: string): Promise<PackRecord | undefined> {
    if (key === "") return undefined;
    const records = await this.block(this.blockIndexFor(key));
    const i = lowerBound(records, key);
    return i < records.length && records[i].k === key ? records[i] : undefined;
  }

  // Records whose key starts with prefix, in key order, from at most maxBlocks blocks. Keys with one prefix are contiguous.
  async prefixRecords(prefix: string, maxBlocks: number): Promise<PackRecord[]> {
    const out: PackRecord[] = [];
    const first = this.blockIndexFor(prefix);
    const end = Math.min(this.manifest.blocks.length, first + maxBlocks);
    for (let b = first; b < end; b++) {
      const records = await this.block(b);
      for (let i = lowerBound(records, prefix); i < records.length; i++) {
        if (!records[i].k.startsWith(prefix)) return out;
        out.push(records[i]);
      }
    }
    return out;
  }

  // Last block whose first key is <= key (block 0 when key sorts before everything).
  private blockIndexFor(key: string): number {
    const blocks = this.manifest.blocks;
    let lo = 0;
    let hi = blocks.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (blocks[mid].first <= key) lo = mid;
      else hi = mid - 1;
    }
    return lo;
  }

  private block(index: number): Promise<PackRecord[]> {
    const file = this.manifest.blocks[index].file;
    const cacheKey = `${this.id}\u0000${file}`;
    const cached = this.cache.get(cacheKey);
    if (cached) return cached;
    // The cache holds the pending promise, so concurrent lookups share one load.
    const load = this.loader(file)
      .then((bytes) => decodeBlock(bytes))
      .catch((cause: unknown) => {
        this.cache.delete(cacheKey);
        throw new PackIncompleteError(this.id, file, cause);
      });
    this.cache.set(cacheKey, load);
    return load;
  }
}

function lowerBound(records: PackRecord[], key: string): number {
  let lo = 0;
  let hi = records.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (records[mid].k < key) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}
