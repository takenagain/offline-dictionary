import { normaliseKey } from "../pack/normalise";
import type { Pack } from "../pack/pack";

export const SUGGESTION_LIMIT = 20;
// Keys read per pack and prefix variant. Ranking happens over this window, which keeps memory bounded.
const SCAN_LIMIT = 200;

// While typing, a space and a hyphen are interchangeable, so a prefix also searches its variants.
export function prefixVariants(query: string): string[] {
  const q = normaliseKey(query);
  if (q === "") return [];
  const parts = q.split(/[ -]+/).filter((p) => p !== "");
  if (parts.length < 2) return [q];
  return unique([q, parts.join(" "), parts.join("-"), parts.join("")]);
}

// Exact match first, then shorter keys, then plain key order. Duplicates removed.
export function rankSuggestions(query: string, keys: string[], limit = SUGGESTION_LIMIT): string[] {
  const exact = new Set(prefixVariants(query));
  const ranked = unique(keys).sort((a, b) => {
    const byExact = Number(exact.has(b)) - Number(exact.has(a));
    if (byExact !== 0) return byExact;
    if (a.length !== b.length) return a.length - b.length;
    return a < b ? -1 : a > b ? 1 : 0;
  });
  return ranked.slice(0, limit);
}

export async function suggest(packs: Pack[], query: string): Promise<string[]> {
  const variants = prefixVariants(query);
  if (variants.length === 0) return [];
  const found: string[] = [];
  for (const pack of packs) {
    for (const variant of variants) {
      found.push(...(await pack.prefixKeys(variant, SCAN_LIMIT)));
    }
  }
  return rankSuggestions(query, found);
}

function unique(values: string[]): string[] {
  return [...new Set(values)];
}
