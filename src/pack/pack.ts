import { Block } from "./block";
import type { PackManifest, PackRecord } from "./format";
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

// One installed pack. Startup needs only the manifest; blocks load when a lookup or prefix search needs them.
export class Pack {
  constructor(
    readonly manifest: PackManifest,
    private readonly loader: BlockLoader,
    private readonly cache: LruCache<string, Promise<Block>>,
  ) {}

  get id(): string {
    return this.manifest.id;
  }

  async getRecord(key: string): Promise<PackRecord | undefined> {
    if (key === "") return undefined;
    return this.read(this.blockIndexFor(key), (block) => block.find(key));
  }

  // Records whose key starts with prefix, in key order, one block at a time, from at most maxBlocks blocks.
  // The caller can stop in between, and nobody holds the records of all blocks at once.
  async *prefixRecords(prefix: string, maxBlocks: number): AsyncGenerator<PackRecord[]> {
    const blocks = this.manifest.blocks;
    const first = this.blockIndexFor(prefix);
    const end = Math.min(blocks.length, first + maxBlocks);
    for (let b = first; b < end; b++) {
      // Keys with one prefix are contiguous, so a later block that begins past the prefix has none.
      if (b > first && !blocks[b].first.startsWith(prefix)) return;
      yield await this.read(b, (block) => block.startingWith(prefix));
    }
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

  private async read<T>(index: number, take: (block: Block) => T): Promise<T> {
    const file = this.manifest.blocks[index].file;
    const cacheKey = `${this.id}\u0000${file}`;
    let block = this.cache.get(cacheKey);
    if (!block) {
      // The cache holds the pending promise, so concurrent lookups share one load.
      block = this.loader(file).then((bytes) => Block.unpack(bytes));
      this.cache.set(cacheKey, block);
    }
    try {
      return take(await block);
    } catch (cause) {
      this.cache.delete(cacheKey);
      throw new PackIncompleteError(this.id, file, cause);
    }
  }
}
