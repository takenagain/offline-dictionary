import { unzipSync } from "fflate";
import { BLOCK_FILE_PATTERN, validateManifest, ManifestError, type PackManifest } from "../pack/format";

export class PackZipError extends Error {}

export interface CheckedPack {
  manifest: PackManifest;
  // Takes one block out of the zip. One at a time, because the largest dictionary has 50 MB of them.
  block(file: string): Uint8Array;
}

// Validates a downloaded pack zip. Only manifest.json and the blocks the manifest lists may sit at the root.
export function checkPackZip(bytes: Uint8Array, expectedId?: string): CheckedPack {
  const names = new Set<string>();
  let manifestBytes: Uint8Array | undefined;
  try {
    manifestBytes = unzipSync(bytes, {
      filter: ({ name }) => {
        names.add(name);
        return name === "manifest.json";
      },
    })["manifest.json"];
  } catch {
    throw new PackZipError("the download is not a valid zip file");
  }
  for (const name of names) {
    if (name !== "manifest.json" && !BLOCK_FILE_PATTERN.test(name)) {
      throw new PackZipError(`unexpected file ${JSON.stringify(name)} in pack`);
    }
  }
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
  for (const file of listed) if (!names.has(file)) throw new PackZipError(`missing block ${file}`);
  return { manifest, block: (file) => unzipSync(bytes, { filter: ({ name }) => name === file })[file] };
}

export async function sha256Hex(bytes: Uint8Array): Promise<string> {
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes as Uint8Array<ArrayBuffer>);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}
