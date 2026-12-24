import { normaliseKey } from "../pack/normalise";
import type { PackRecord } from "../pack/format";
import type { Pack } from "../pack/pack";

export const SUGGESTION_LIMIT = 20;
// Blocks read per pack and prefix variant. Ranking happens over this window, which bounds the work for one-letter prefixes.
const SCAN_BLOCKS = 8;

// While typing, a space and a hyphen are interchangeable, so a prefix also searches its variants.
export function prefixVariants(query: string): string[] {
  const q = normaliseKey(query);
  if (q === "") return [];
  const parts = q.split(/[ -]+/).filter((p) => p !== "");
  if (parts.length < 2) return [q];
  return unique([q, parts.join(" "), parts.join("-"), parts.join("")]);
}

// Exact match first, then words with more senses (a good stand-in for how common a word is), then shorter keys, then key order.
// The search ends early, without a result, once it is out of date: the user has typed on.
export async function suggest(packs: Pack[], query: string, outdated: () => boolean = () => false): Promise<string[]> {
  const variants = prefixVariants(query);
  if (variants.length === 0) return [];
  const found = new Map<string, number>();
  for (const pack of packs) {
    for (const variant of variants) {
      for await (const records of pack.prefixRecords(variant, SCAN_BLOCKS)) {
        if (outdated()) return [];
        for (const record of records) found.set(record.k, (found.get(record.k) ?? 0) + senseCount(record));
      }
    }
  }
  const exact = new Set(variants);
  return [...found.keys()]
    .sort(
      (a, b) =>
        Number(exact.has(b)) - Number(exact.has(a)) ||
        (found.get(b) ?? 0) - (found.get(a) ?? 0) ||
        a.length - b.length ||
        (a < b ? -1 : 1),
    )
    .slice(0, SUGGESTION_LIMIT);
}

// Proper nouns do not count: a place name can have dozens of senses, one per town.
function senseCount(record: PackRecord): number {
  return (record.e ?? []).reduce((sum, entry) => sum + (entry.p === "proper noun" ? 0 : (entry.s?.length ?? 0)), 0);
}

function unique(values: string[]): string[] {
  return [...new Set(values)];
}
