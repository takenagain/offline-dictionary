// Pack format 1: types and manifest validation. No Obsidian or Node imports.

export interface Sense {
  d: string;
  t?: string[];
  x?: string[];
  y?: string[];
  a?: string[];
}

export interface Entry {
  w: string;
  p?: string;
  i?: string;
  o?: string;
  s: Sense[];
  y?: string[];
  a?: string[];
}

export interface PackRecord {
  k: string;
  e?: Entry[];
  f?: string[];
}

export interface BlockRef {
  file: string;
  first: string;
}

export interface PackManifest {
  format: 1;
  id: string;
  name: string;
  language: string;
  languageName: string;
  glossLanguage?: string;
  version: string;
  license?: string;
  attribution?: string;
  sourceUrl?: string;
  entryCount?: number;
  bytes?: number;
  blocks: BlockRef[];
}

export class ManifestError extends Error {}

export const PACK_ID_PATTERN = /^[a-z0-9-]+$/;
export const BLOCK_FILE_PATTERN = /^b\d+\.json\.gz$/;

export function validateManifest(value: unknown): PackManifest {
  if (!isObject(value)) throw new ManifestError("manifest is not an object");
  if (value.format !== 1) throw new ManifestError("unsupported pack format");
  const id = requireString(value, "id");
  if (!PACK_ID_PATTERN.test(id)) throw new ManifestError(`invalid pack id "${id}"`);
  for (const field of ["name", "language", "languageName", "version"]) requireString(value, field);
  for (const field of ["glossLanguage", "license", "attribution", "sourceUrl"]) {
    if (value[field] !== undefined && typeof value[field] !== "string") {
      throw new ManifestError(`${field} must be a string`);
    }
  }
  for (const field of ["entryCount", "bytes"]) {
    if (value[field] !== undefined && (typeof value[field] !== "number" || value[field] < 0)) {
      throw new ManifestError(`${field} must be a non-negative number`);
    }
  }
  if (!Array.isArray(value.blocks) || value.blocks.length === 0) {
    throw new ManifestError("manifest lists no blocks");
  }
  const seenFiles = new Set<string>();
  const blocks: BlockRef[] = value.blocks.map((b: unknown) => {
    if (!isObject(b)) throw new ManifestError("block entry is not an object");
    const file = requireString(b, "file");
    if (!BLOCK_FILE_PATTERN.test(file)) throw new ManifestError(`invalid block name "${file}"`);
    if (seenFiles.has(file)) throw new ManifestError(`duplicate block "${file}"`);
    seenFiles.add(file);
    return { file, first: requireString(b, "first") };
  });
  for (let i = 1; i < blocks.length; i++) {
    if (!(blocks[i - 1].first < blocks[i].first)) {
      throw new ManifestError("blocks are not in key order");
    }
  }
  return { ...(value as unknown as PackManifest), blocks };
}

export function decodeBlockJson(text: string): PackRecord[] {
  const parsed: unknown = JSON.parse(text);
  if (!Array.isArray(parsed)) throw new Error("block is not an array");
  for (const r of parsed) {
    if (!isObject(r) || typeof r.k !== "string") throw new Error("block record has no key");
  }
  return parsed as PackRecord[];
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function requireString(o: Record<string, unknown>, field: string): string {
  const v = o[field];
  if (typeof v !== "string" || v === "") throw new ManifestError(`${field} is missing`);
  return v;
}
