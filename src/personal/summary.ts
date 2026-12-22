import type { DictionaryResult } from "../lookup/lookup";
import { stripOuterPunctuation } from "../lookup/lookup";
import type { Entry } from "../pack/format";
import type { Definition, Quote, WordRecord } from "./note";

export const MAX_DEFINITIONS = 3;
export const MAX_SYNONYMS = 8;

// What a saved word stores: the first sense per part of speech (max 3) and synonyms (max 8), both named by dictionary.
export function recordFor(query: string, results: DictionaryResult[], savedOn: string, quote?: Quote): WordRecord {
  const definitions: Definition[] = [];
  const seenPos = new Set<string>();
  const synonyms: string[] = [];
  const seenSyn = new Set<string>();

  for (const result of results) {
    if (result.status !== "found") continue;
    for (const entry of sourceEntries(result)) {
      const sense = entry.s?.[0];
      if (sense?.d) {
        const pos = (entry.p ?? "").trim() || "entry";
        if (!seenPos.has(pos) && definitions.length < MAX_DEFINITIONS) {
          seenPos.add(pos);
          definitions.push({ pos, text: sense.d.replace(/\s+/g, " ").trim(), dictionary: result.dictionaryName });
        }
      }
      for (const syn of [...(entry.y ?? []), ...(sense?.y ?? [])]) {
        const key = syn.toLowerCase();
        if (!seenSyn.has(key) && synonyms.length < MAX_SYNONYMS) {
          seenSyn.add(key);
          synonyms.push(syn);
        }
      }
    }
  }

  return { heading: headwordFor(query, results), definitions, synonyms, quote, savedOn };
}

// The word as the dictionary spells it when it has an entry, otherwise the query as typed (without outer punctuation).
export function headwordFor(query: string, results: DictionaryResult[]): string {
  const own = results.find((r) => r.status === "found" && r.entries.length > 0)?.entries[0]?.w?.trim();
  return own || stripOuterPunctuation(query.trim().replace(/\s+/g, " ")) || query.trim();
}

// Own entries when the word has them, otherwise the lemma's entries (for an inflected form).
function sourceEntries(result: DictionaryResult): Entry[] {
  return result.entries.length > 0 ? result.entries : result.forms.flatMap((f) => f.entries);
}
