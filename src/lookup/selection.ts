const MAX_CHARS = 80;
const MAX_WORDS = 6;
const MAX_CONTEXT = 300;

// A highlight is looked up only when it is one line, at most 6 words and 80 characters, with a letter in it.
export function cleanSelection(text: string): string | null {
  const t = text.trim();
  if (t === "" || /[\r\n]/.test(t)) return null;
  if (t.length > MAX_CHARS) return null;
  if (t.split(/\s+/).length > MAX_WORDS) return null;
  if (!/\p{L}/u.test(t)) return null;
  return t;
}

// The sentence that holds the selection, given the text on both sides of it. A full stop ends a sentence only before a
// space, so "1.5" and "example.com" stay whole. Text without full stops (a PDF page, a table) is cut at a word boundary.
export function sentenceAround(before: string, selected: string, after: string): string {
  const head = before.replace(/\s+/g, " ").replace(/^.*[.!?]+["')\]”’]*\s/, "").trimStart();
  const tail = /^.*?[.!?]+["')\]”’]*(?=\s|$)/.exec(after.replace(/\s+/g, " "))?.[0] ?? after.replace(/\s+/g, " ").trimEnd();
  const shortHead = head.length > MAX_CONTEXT ? `… ${head.slice(-MAX_CONTEXT).replace(/^\S*\s/, "")}` : head;
  const shortTail = tail.length > MAX_CONTEXT ? `${tail.slice(0, MAX_CONTEXT).replace(/\s\S*$/, "")} …` : tail;
  return `${shortHead}${selected.replace(/\s+/g, " ")}${shortTail}`.trim();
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
