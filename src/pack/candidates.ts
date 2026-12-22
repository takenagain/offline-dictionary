import { normaliseKey } from "./normalise";

// Keys to try, in order, for one query. The first key that yields entries wins.
// Order: exact, outer punctuation stripped, possessive removed, separator variants,
// then diacritic-folded forms (only useful when the pack has the folded key).
export function candidateKeys(query: string): string[] {
  const exact = normaliseKey(query);
  if (exact === "") return [];

  const stripped = exact.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
  const possessive = removePossessive(stripped);
  const bases = unique([exact, stripped, possessive].filter((k) => k !== ""));

  const ordered = [...bases];
  for (const base of bases) ordered.push(...separatorVariants(base));

  const folded = ordered.map(foldDiacritics);
  return unique([...ordered, ...folded]);
}

function removePossessive(key: string): string {
  if (key.endsWith("'s")) return key.slice(0, -2);
  if (key.endsWith("s'")) return key.slice(0, -1);
  return key;
}

function separatorVariants(key: string): string[] {
  if (!/[ -]/.test(key)) return [];
  const parts = key.split(/[ -]+/).filter((p) => p !== "");
  if (parts.length < 2) return [];
  return [parts.join("-"), parts.join(" "), parts.join("")];
}

function foldDiacritics(key: string): string {
  return key.normalize("NFD").replace(/\p{M}+/gu, "").normalize("NFC");
}

function unique(values: string[]): string[] {
  return [...new Set(values)];
}
