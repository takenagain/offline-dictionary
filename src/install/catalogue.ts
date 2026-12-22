import { PACK_ID_PATTERN } from "../pack/format";

export interface CataloguePack {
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
  url: string;
  zipBytes: number;
  sha256: string; // lowercase hex
}

export interface Catalogue {
  format: 1;
  packs: CataloguePack[];
}

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1"]);

export class CatalogueError extends Error {}

export function parseCatalogue(value: unknown): Catalogue {
  if (!isObject(value)) throw new CatalogueError("catalogue is not an object");
  if (value.format !== 1) throw new CatalogueError("unsupported catalogue format");
  if (!Array.isArray(value.packs)) throw new CatalogueError("catalogue has no packs list");
  return { format: 1, packs: value.packs.map(parsePack) };
}

export interface LanguageGroup {
  language: string;
  languageName: string;
  packs: CataloguePack[];
}

export function groupByLanguage(packs: CataloguePack[]): LanguageGroup[] {
  const groups = new Map<string, LanguageGroup>();
  for (const p of packs) {
    const g = groups.get(p.language) ?? { language: p.language, languageName: p.languageName, packs: [] };
    g.packs.push(p);
    groups.set(p.language, g);
  }
  return [...groups.values()].sort((a, b) => a.languageName.localeCompare(b.languageName, "en"));
}

export function compareVersions(a: string, b: string): number {
  return a.localeCompare(b, "en", { numeric: true });
}

// Plain http is only for a server on this computer. The checksum comes from the catalogue, so the catalogue must be safe from tampering.
export function isAllowedUrl(url: string): boolean {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || (u.protocol === "http:" && LOCAL_HOSTS.has(u.hostname));
  } catch {
    return false;
  }
}

function parsePack(value: unknown): CataloguePack {
  if (!isObject(value)) throw new CatalogueError("catalogue pack is not an object");
  const id = str(value, "id");
  if (!PACK_ID_PATTERN.test(id)) throw new CatalogueError(`invalid pack id "${id}" in catalogue`);
  const sha256 = str(value, "sha256");
  if (!/^[0-9a-fA-F]{64}$/.test(sha256)) throw new CatalogueError(`sha256 of ${id} is not 64 hex characters`);
  const url = str(value, "url");
  if (!isAllowedUrl(url)) throw new CatalogueError(`url of ${id} does not start with https://`);
  if (typeof value.zipBytes !== "number" || value.zipBytes < 0) throw new CatalogueError(`zipBytes of ${id} is missing`);
  return {
    id,
    name: str(value, "name"),
    language: str(value, "language"),
    languageName: str(value, "languageName"),
    glossLanguage: optStr(value, "glossLanguage"),
    version: str(value, "version"),
    license: optStr(value, "license"),
    attribution: optStr(value, "attribution"),
    sourceUrl: optStr(value, "sourceUrl"),
    entryCount: typeof value.entryCount === "number" ? value.entryCount : undefined,
    bytes: typeof value.bytes === "number" ? value.bytes : undefined,
    url,
    zipBytes: value.zipBytes,
    sha256: sha256.toLowerCase(),
  };
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function str(o: Record<string, unknown>, field: string): string {
  const v = o[field];
  if (typeof v !== "string" || v === "") throw new CatalogueError(`${field} is missing in catalogue`);
  return v;
}

function optStr(o: Record<string, unknown>, field: string): string | undefined {
  return typeof o[field] === "string" ? o[field] : undefined;
}
