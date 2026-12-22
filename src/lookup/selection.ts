const MAX_CHARS = 80;
const MAX_WORDS = 6;

// A highlight is looked up only when it is one line, at most 6 words and 80 characters, with a letter in it.
export function cleanSelection(text: string): string | null {
  const t = text.trim();
  if (t === "" || /[\r\n]/.test(t)) return null;
  if (t.length > MAX_CHARS) return null;
  if (t.split(/\s+/).length > MAX_WORDS) return null;
  if (!/\p{L}/u.test(t)) return null;
  return t;
}

// The sentence of a block that contains the selection. Falls back to the whole block.
export function sentenceAround(block: string, selected: string): string {
  const text = block.replace(/\s+/g, " ").trim();
  const needle = selected.replace(/\s+/g, " ").trim().toLowerCase();
  if (needle === "") return text;
  const sentences = text.match(/[^.!?]+(?:[.!?]+["')\]]*|$)/g) ?? [text];
  const hit = sentences.find((s) => s.toLowerCase().includes(needle));
  return hit ? hit.trim() : text;
}

// The word covering a character offset in a line, or null when the offset is between words.
export function wordAt(line: string, offset: number): string | null {
  const pattern = /[\p{L}\p{N}'’-]+/gu;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(line)) !== null) {
    const start = match.index;
    const end = start + match[0].length;
    if (offset >= start && offset <= end) {
      const word = match[0].replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
      return word === "" ? null : word;
    }
  }
  return null;
}
