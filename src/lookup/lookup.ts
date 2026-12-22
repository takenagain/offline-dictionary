import { candidateKeys } from "../pack/candidates";
import { normaliseKey } from "../pack/normalise";
import { PackIncompleteError, type Pack } from "../pack/pack";
import type { Entry } from "../pack/format";

export interface FormLookup {
  lemma: string;
  entries: Entry[];
}

export interface DictionaryResult {
  dictionaryId: string;
  dictionaryName: string;
  attribution?: string;
  license?: string;
  status: "found" | "missing" | "incomplete";
  // The key that matched (may differ from the query by punctuation, possessive, separators or folding).
  key?: string;
  entries: Entry[];
  forms: FormLookup[];
  message?: string;
}

export const INCOMPLETE_MESSAGE = "Still syncing or incomplete. Try again when the download has finished.";

// Resolves one query in one dictionary. Stops at the first candidate key that yields entries or forms.
export async function lookupPack(pack: Pack, query: string): Promise<DictionaryResult> {
  const base = {
    dictionaryId: pack.id,
    dictionaryName: pack.manifest.name,
    attribution: pack.manifest.attribution,
    license: pack.manifest.license,
  };
  try {
    for (const key of candidateKeys(query)) {
      const record = await pack.getRecord(key);
      if (!record || (!record.e?.length && !record.f?.length)) continue;
      const forms: FormLookup[] = [];
      for (const raw of record.f ?? []) {
        const lemma = normaliseKey(raw);
        const lemmaRecord = await pack.getRecord(lemma);
        forms.push({ lemma, entries: lemmaRecord?.e ?? [] });
      }
      return { ...base, status: "found", key, entries: record.e ?? [], forms };
    }
    return { ...base, status: "missing", entries: [], forms: [] };
  } catch (err) {
    if (err instanceof PackIncompleteError) {
      return { ...base, status: "incomplete", entries: [], forms: [], message: INCOMPLETE_MESSAGE };
    }
    throw err;
  }
}

// One section per dictionary, in the order given. Packs are read one at a time to keep memory down.
export async function lookupAll(packs: Pack[], query: string): Promise<DictionaryResult[]> {
  const out: DictionaryResult[] = [];
  for (const pack of packs) out.push(await lookupPack(pack, query));
  return out;
}

export type NotFoundHints =
  | { kind: "words"; words: string[] }
  | { kind: "nearby"; prefix: string }
  | null;

// Nothing found: a phrase offers each word as a lookup; a single word offers a prefix search.
export function nothingFoundHints(query: string, results: DictionaryResult[]): NotFoundHints {
  if (results.some((r) => r.status === "found")) return null;
  const normal = normaliseKey(query);
  if (normal === "") return null;
  if (/\s/.test(normal)) {
    const words = unique(normal.split(/\s+/).map(stripOuterPunctuation).filter((w) => w !== ""));
    return words.length > 0 ? { kind: "words", words } : null;
  }
  const word = stripOuterPunctuation(normal);
  if (word === "") return null;
  const chars = Array.from(word);
  return { kind: "nearby", prefix: chars.slice(0, Math.max(1, chars.length - 1)).join("") };
}

export function stripOuterPunctuation(s: string): string {
  return s.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
}

function unique(values: string[]): string[] {
  return [...new Set(values)];
}
