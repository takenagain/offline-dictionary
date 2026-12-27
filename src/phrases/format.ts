// Phrase pack format 1, as far as the plugin reads it. The Rust engine checks the rest. See docs/phrase-pack-format.md.

export const PHRASE_PACK_ID = "tatoeba-en";
export const VERSION_PATTERN = /^[a-z0-9-]+$/;
const BLOCK_PATTERN = /^([st]\d+|users)\.bin$/;

export interface PhraseManifest {
  name: string;
  version: string;
  license: string;
  sentences: number;
  bytes: number;
  blocks: string[];
}

export function parsePhraseManifest(bytes: Uint8Array): PhraseManifest {
  const m = JSON.parse(new TextDecoder().decode(bytes)) as Record<string, unknown> | null;
  if (typeof m !== "object" || m === null || m.format !== 1 || m.id !== PHRASE_PACK_ID) {
    throw new Error("this is not a phrase pack that this version of the plugin can use");
  }
  const { name, version, license, sentences, bytes: size, blocks } = m;
  if (typeof name !== "string" || typeof version !== "string" || typeof license !== "string") throw new Error("the manifest is damaged");
  if (typeof sentences !== "number" || typeof size !== "number" || typeof blocks !== "object" || blocks === null) {
    throw new Error("the manifest is damaged");
  }
  const files = Object.keys(blocks);
  if (!VERSION_PATTERN.test(version) || files.length === 0 || !files.every((f) => BLOCK_PATTERN.test(f))) {
    throw new Error("the manifest has a name that is not allowed");
  }
  return { name, version, license, sentences, bytes: size, blocks: files };
}
