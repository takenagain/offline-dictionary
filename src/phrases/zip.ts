import { unzipSync } from "fflate";
import { parsePhraseManifest, type PhraseManifest } from "./format";

// More than any file of an honest pack. A damaged or hostile zip must not fill the memory.
const MAX_FILE_BYTES = 8 * 1024 * 1024;

export interface PhraseZip {
  manifest: PhraseManifest;
  read(name: string): Uint8Array;
}

// Opens the zip of a phrase pack. It must hold manifest.json and the listed blocks at its root, and nothing else.
export function openPhraseZip(bytes: Uint8Array): PhraseZip {
  const names = new Set<string>();
  let largest = 0;
  try {
    unzipSync(bytes, {
      filter: ({ name, originalSize }) => {
        largest = Math.max(largest, originalSize);
        names.add(name);
        return false;
      },
    });
  } catch {
    throw new Error("this is not a valid zip file");
  }
  if (largest > MAX_FILE_BYTES) throw new Error("the zip has a file that is too large");
  const read = (name: string): Uint8Array => {
    if (!names.has(name)) throw new Error(`the zip has no ${name}`);
    return unzipSync(bytes, { filter: (file) => file.name === name })[name];
  };
  const manifest = parsePhraseManifest(read("manifest.json"));
  const listed = new Set(["manifest.json", ...manifest.blocks]);
  for (const name of names) if (!listed.has(name)) throw new Error(`the zip has an unexpected file ${JSON.stringify(name)}`);
  for (const name of listed) if (!names.has(name)) throw new Error(`the zip has no ${name}`);
  return { manifest, read };
}
