import { describe, expect, it } from "vitest";
import { gzipSync } from "fflate";
import { buildPack, entry } from "./helpers/pack-fixture";
import { Pack, PackIncompleteError } from "../src/pack/pack";
import { LruCache } from "../src/pack/lru";
import type { Block } from "../src/pack/block";
import { validateManifest, ManifestError } from "../src/pack/format";

const words = ["ant", "apple", "bee", "cat", "catalogue", "cats", "dog", "eel", "fish", "goat", "hen", "ice cream", "kiwi", "lion"];
const records = words.map((k) => ({ k, e: [entry(k, `def of ${k}`)] }));

async function keysOf(pack: Pack, prefix: string, maxBlocks: number): Promise<string[]> {
  const keys: string[] = [];
  for await (const records of pack.prefixRecords(prefix, maxBlocks)) keys.push(...records.map((r) => r.k));
  return keys;
}

function loadFrom(files: Map<string, Uint8Array>, log: string[] = []) {
  return async (file: string) => {
    log.push(file);
    const bytes = files.get(file);
    if (!bytes) throw new Error(`no such file ${file}`);
    return bytes;
  };
}

describe("Pack", () => {
  it("finds a record in any block using the block index", async () => {
    const built = buildPack("p", records, 4);
    const pack = new Pack(built.manifest, loadFrom(built.files), new LruCache(8));
    expect((await pack.getRecord("lion"))?.e?.[0].s[0].d).toBe("def of lion");
    expect((await pack.getRecord("ant"))?.k).toBe("ant");
    expect((await pack.getRecord("ice cream"))?.k).toBe("ice cream");
  });

  it("returns undefined for a missing key, including keys between two stored keys", async () => {
    const built = buildPack("p", records, 4);
    const pack = new Pack(built.manifest, loadFrom(built.files), new LruCache(8));
    expect(await pack.getRecord("cab")).toBeUndefined();
    expect(await pack.getRecord("zzz")).toBeUndefined();
    expect(await pack.getRecord("")).toBeUndefined();
  });

  it("loads only the block a key needs", async () => {
    const built = buildPack("p", records, 4);
    const log: string[] = [];
    const pack = new Pack(built.manifest, loadFrom(built.files, log), new LruCache(8));
    await pack.getRecord("bee");
    expect(log).toEqual(["b0000.json.gz"]);
  });

  it("shares one load between concurrent lookups of the same block", async () => {
    const built = buildPack("p", records, 4);
    const log: string[] = [];
    const pack = new Pack(built.manifest, loadFrom(built.files, log), new LruCache(8));
    await Promise.all([pack.getRecord("ant"), pack.getRecord("apple"), pack.getRecord("ant")]);
    expect(log).toEqual(["b0000.json.gz"]);
  });

  it("evicts least recently used blocks and reloads them", async () => {
    const built = buildPack("p", records, 4);
    const log: string[] = [];
    const pack = new Pack(built.manifest, loadFrom(built.files, log), new LruCache(2));
    await pack.getRecord("ant");
    await pack.getRecord("eel");
    await pack.getRecord("kiwi");
    await pack.getRecord("ant");
    expect(log).toEqual(["b0000.json.gz", "b0001.json.gz", "b0003.json.gz", "b0000.json.gz"]);
  });

  it("drops every block of one pack from the cache on request", async () => {
    const cache = new LruCache<string, Promise<Block>>(8);
    const built = buildPack("p", records, 4);
    const pack = new Pack(built.manifest, loadFrom(built.files), cache);
    await pack.getRecord("ant");
    await pack.getRecord("kiwi");
    cache.deleteMatching((k) => k.startsWith("p\u0000"));
    expect(cache.size).toBe(0);
  });

  it("prefix search crosses block boundaries in key order", async () => {
    const built = buildPack("p", records, 3);
    const pack = new Pack(built.manifest, loadFrom(built.files), new LruCache(8));
    expect(await keysOf(pack, "cat", 20)).toEqual(["cat", "catalogue", "cats"]);
    expect(await keysOf(pack, "", 1)).toEqual(["ant", "apple", "bee"]);
  });

  it("prefix search reads at most the given number of blocks and returns nothing for an absent prefix", async () => {
    const built = buildPack("p", records, 3);
    const pack = new Pack(built.manifest, loadFrom(built.files), new LruCache(8));
    expect(await keysOf(pack, "c", 2)).toEqual(["cat", "catalogue", "cats"]);
    expect(await keysOf(pack, "zq", 20)).toEqual([]);
  });

  it("reports an incomplete pack when a block file is missing", async () => {
    const built = buildPack("p", records, 4);
    built.files.delete("b0001.json.gz");
    const pack = new Pack(built.manifest, loadFrom(built.files), new LruCache(8));
    await expect(pack.getRecord("eel")).rejects.toBeInstanceOf(PackIncompleteError);
    await expect(pack.getRecord("eel")).rejects.toMatchObject({ file: "b0001.json.gz", packId: "p" });
    expect(await pack.getRecord("ant")).toBeDefined();
  });

  it("reports an incomplete pack when a block is damaged", async () => {
    const built = buildPack("p", records, 4);
    built.files.set("b0000.json.gz", gzipSync(new TextEncoder().encode("not json")).subarray(0, 12));
    const pack = new Pack(built.manifest, loadFrom(built.files), new LruCache(8));
    await expect(pack.getRecord("ant")).rejects.toBeInstanceOf(PackIncompleteError);
  });

  it("reports an incomplete pack when one record in a block is damaged", async () => {
    const built = buildPack("p", records, 4);
    const text = JSON.stringify(records.slice(0, 4)).replace('"def of bee"', '"def of bee');
    built.files.set("b0000.json.gz", gzipSync(new TextEncoder().encode(text)));
    const pack = new Pack(built.manifest, loadFrom(built.files), new LruCache(8));
    await expect(pack.getRecord("bee")).rejects.toMatchObject({ file: "b0000.json.gz", packId: "p" });
    await expect(keysOf(pack, "b", 1)).rejects.toBeInstanceOf(PackIncompleteError);
  });

  it("retries a block after it failed once", async () => {
    const built = buildPack("p", records, 4);
    const good = built.files.get("b0000.json.gz")!;
    let calls = 0;
    const pack = new Pack(
      built.manifest,
      async () => {
        calls++;
        if (calls === 1) throw new Error("sync still running");
        return good;
      },
      new LruCache(8),
    );
    await expect(pack.getRecord("ant")).rejects.toBeInstanceOf(PackIncompleteError);
    expect((await pack.getRecord("ant"))?.k).toBe("ant");
  });
});

describe("validateManifest", () => {
  const base = () => buildPack("wiktionary-en", records, 4).manifest;

  it("accepts a well-formed manifest", () => {
    expect(validateManifest(base()).id).toBe("wiktionary-en");
  });

  it("rejects the wrong format number", () => {
    expect(() => validateManifest({ ...base(), format: 2 })).toThrow(ManifestError);
  });

  it("rejects an id outside lowercase letters, digits and hyphens", () => {
    expect(() => validateManifest({ ...base(), id: "../evil" })).toThrow(/invalid pack id/);
    expect(() => validateManifest({ ...base(), id: "Upper" })).toThrow(/invalid pack id/);
  });

  it("rejects block names that are not b<digits>.json.gz", () => {
    const m = base();
    m.blocks[0].file = "../b0000.json.gz";
    expect(() => validateManifest(m)).toThrow(/invalid block name/);
    m.blocks[0].file = "manifest.json";
    expect(() => validateManifest(m)).toThrow(/invalid block name/);
  });

  it("rejects blocks that are not in key order", () => {
    const m = base();
    m.blocks.reverse();
    expect(() => validateManifest(m)).toThrow(/key order/);
  });

  it("rejects a manifest with no blocks", () => {
    expect(() => validateManifest({ ...base(), blocks: [] })).toThrow(/no blocks/);
  });
});
