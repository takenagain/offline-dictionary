// Key normalisation. Must match the pack builder exactly, so keep it byte-for-byte identical in intent.
export function normaliseKey(input: string): string {
  return input
    .normalize("NFC")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u2010\u2011]/g, "-")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}
