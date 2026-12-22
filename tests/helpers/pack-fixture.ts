import { gzipSync } from "fflate";
import type { BlockRef, PackManifest, PackRecord } from "../../src/pack/format";

export interface BuiltPack {
  manifest: PackManifest;
  files: Map<string, Uint8Array>;
}

// Builds an in-memory pack the way the pack builder does: records sorted by k, cut into blocks.
export function buildPack(
  id: string,
  records: PackRecord[],
  perBlock: number,
  extra: Partial<PackManifest> = {},
): BuiltPack {
  const sorted = [...records].sort((a, b) => (a.k < b.k ? -1 : a.k > b.k ? 1 : 0));
  const files = new Map<string, Uint8Array>();
  const blocks: BlockRef[] = [];
  for (let start = 0, n = 0; start < sorted.length; start += perBlock, n++) {
    const slice = sorted.slice(start, start + perBlock);
    const file = `b${String(n).padStart(4, "0")}.json.gz`;
    files.set(file, gzipSync(new TextEncoder().encode(JSON.stringify(slice))));
    blocks.push({ file, first: slice[0].k });
  }
  const manifest: PackManifest = {
    format: 1,
    id,
    name: `Test ${id}`,
    language: "en",
    languageName: "English",
    glossLanguage: "en",
    version: "2026-10-01",
    license: "CC BY-SA 4.0",
    attribution: "Test fixture",
    sourceUrl: "https://example.invalid/",
    entryCount: sorted.length,
    bytes: 0,
    blocks,
    ...extra,
  };
  return { manifest, files };
}

export function entry(w: string, def: string, p = "noun") {
  return { w, p, s: [{ d: def }] };
}
