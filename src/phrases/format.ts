// Phrase pack format 1, as far as the plugin reads it. The Rust engine checks the rest. See docs/phrase-pack-format.md.

// The sources that the plugin offers, in the order in which it shows them. Each one is optional and works alone.
export const PHRASE_SOURCES = [
  { id: "tatoeba-en", name: "Tatoeba", about: "1.5 million everyday sentences by native speakers. Shows how a phrase is used, below its dictionary entries." },
  { id: "workplace-se", name: "Workplace Stack Exchange", about: "Sentences about work, from questions and answers. Not all are by native speakers." },
] as const;
export type PhraseSource = (typeof PHRASE_SOURCES)[number];

export const VERSION_PATTERN = /^[a-z0-9-]+$/;
const BLOCK_PATTERN = /^([st]\d+|users)\.bin$/;

export interface PhraseManifest {
  id: string;
  name: string;
  version: string;
  license: string;
  sentences: number;
  bytes: number;
  blocks: string[];
}

export function parsePhraseManifest(bytes: Uint8Array): PhraseManifest {
  const m = JSON.parse(new TextDecoder().decode(bytes)) as Record<string, unknown> | null;
  if (typeof m !== "object" || m === null || m.format !== 1 || !PHRASE_SOURCES.some((s) => s.id === m.id)) {
    throw new Error("this is not a phrase pack that this version of the plugin can use");
  }
  const { id, name, version, license, sentences, bytes: size, blocks } = m;
  if (typeof id !== "string" || typeof name !== "string" || typeof version !== "string" || typeof license !== "string") throw new Error("the manifest is damaged");
  if (typeof sentences !== "number" || typeof size !== "number" || typeof blocks !== "object" || blocks === null) {
    throw new Error("the manifest is damaged");
  }
  const files = Object.keys(blocks);
  if (!VERSION_PATTERN.test(version) || files.length === 0 || !files.every((f) => BLOCK_PATTERN.test(f))) {
    throw new Error("the manifest has a name that is not allowed");
  }
  return { id, name, version, license, sentences, bytes: size, blocks: files };
}
