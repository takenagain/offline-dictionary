import { unzipSync } from "fflate";
import { BLOCK_FILE_PATTERN, validateManifest, ManifestError, type PackManifest } from "../pack/format";

export class PackZipError extends Error {}

export interface CheckedPack {
  manifest: PackManifest;
  files: Map<string, Uint8Array>; // manifest.json plus every block, by file name
}

// Validates a downloaded pack zip. Only manifest.json and the blocks the manifest lists may sit at the root.
export function checkPackZip(bytes: Uint8Array, expectedId?: string): CheckedPack {
  let entries: Record<string, Uint8Array>;
  try {
    entries = unzipSync(bytes);
  } catch {
    throw new PackZipError("the download is not a valid zip file");
  }
  const names = Object.keys(entries);
  for (const name of names) {
    if (name !== "manifest.json" && !BLOCK_FILE_PATTERN.test(name)) {
      throw new PackZipError(`unexpected file ${JSON.stringify(name)} in pack`);
    }
  }
  const manifestBytes = entries["manifest.json"];
  if (!manifestBytes) throw new PackZipError("pack has no manifest.json");

  let manifest: PackManifest;
  try {
    manifest = validateManifest(JSON.parse(new TextDecoder().decode(manifestBytes)));
  } catch (err) {
    if (err instanceof ManifestError) throw new PackZipError(`manifest: ${err.message}`);
    throw new PackZipError("manifest.json is not valid JSON");
  }
  if (expectedId !== undefined && manifest.id !== expectedId) {
    throw new PackZipError(`pack id is "${manifest.id}" but the catalogue says "${expectedId}"`);
  }

  const listed = new Set(manifest.blocks.map((b) => b.file));
  for (const name of names) {
    if (name !== "manifest.json" && !listed.has(name)) throw new PackZipError(`unexpected file ${JSON.stringify(name)} in pack`);
  }
  const files = new Map<string, Uint8Array>([["manifest.json", manifestBytes]]);
  for (const file of listed) {
    const data = entries[file];
    if (!data) throw new PackZipError(`missing block ${file}`);
    files.set(file, data);
  }
  return { manifest, files };
}

export async function sha256Hex(bytes: Uint8Array): Promise<string> {
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes as Uint8Array<ArrayBuffer>);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}
