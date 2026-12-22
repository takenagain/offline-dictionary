// Key normalisation. Must match norm() in tools/dictionaries/build_packs.py.
export function normaliseKey(input: string): string {
  return input
    .normalize("NFC")
    .replace(/[\u2018\u2019\u02bc]/g, "'")
    .replace(/[\u2010\u2011]/g, "-")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}
