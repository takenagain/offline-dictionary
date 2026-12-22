// The personal dictionary is an ordinary Markdown note. This module reads and writes its "## word" sections
// and touches nothing else: every line outside the target section is kept byte for byte.
import { normaliseKey } from "../pack/normalise";

export interface Definition {
  pos: string;
  text: string;
  dictionary: string;
}

export interface Quote {
  sentence: string;
  sourcePath: string; // vault path, with or without .md
}

export interface WordRecord {
  heading: string;
  definitions: Definition[];
  synonyms: string[];
  quote?: Quote;
  savedOn: string; // YYYY-MM-DD
}

export interface NoteEntry {
  heading: string;
  id: string;
  definitions: Definition[];
  synonyms: string[];
  savedOn?: string;
}

export interface AddResult {
  content: string;
  changed: boolean;
}

export interface RemoveResult {
  content: string;
  found: boolean;
  userText: boolean;
}

// Words compare by normalised key, with hyphens and spaces alike.
export function wordId(text: string): string {
  return normaliseKey(text).replace(/[ -]+/g, " ").trim();
}

const DEFINITION_LINE = /^- \*([^*]+)\* — (.*) \[([^\]]*)\]$/;
const DEFINITION_SHAPE = /^- \*[^*]+\* — .* \[[^\]]*\]$/;
const SYNONYM_LINE = /^Synonyms: (.*)$/;
const SAVED_LINE = /^Saved: (\d{4}-\d{2}-\d{2})$/;
const QUOTE_LINE = /^> /;
const SOURCE_LINE = /^> Source: \[\[.*\]\]$/;
const HEADING_LINE = /^##\s+(.+?)\s*$/;
const SECTION_END = /^#{1,2}\s/;

interface Section {
  start: number; // index of the "## " line
  end: number; // exclusive; the next "# " or "## " line, or the end of the file
  heading: string;
}

export function addWord(content: string, record: WordRecord): AddResult {
  const cr = content.includes("\r\n") ? "\r" : "";
  const lines = content.split("\n");
  const section = findSection(lines, record.heading);

  if (!section) {
    return { content: appendSection(lines, recordLines(record, cr), cr), changed: true };
  }
  if (!record.quote) return { content, changed: false };

  const quote = quoteLines(record.quote, cr);
  const already = lines
    .slice(section.start, section.end)
    .some((l) => stripCr(l) === stripCr(quote[0]));
  if (already) return { content, changed: false };

  let last = section.end - 1;
  while (last > section.start && stripCr(lines[last]).trim() === "") last--;
  const updated = [...lines.slice(0, last + 1), "" + cr, ...quote, ...lines.slice(last + 1)];
  return { content: updated.join("\n"), changed: true };
}

export function removeWord(content: string, heading: string): RemoveResult {
  const lines = content.split("\n");
  const section = findSection(lines, heading);
  if (!section) return { content, found: false, userText: false };
  const body = lines.slice(section.start + 1, section.end).map(stripCr);
  const userText = !isPluginWritten(body);
  const remaining = [...lines.slice(0, section.start), ...lines.slice(section.end)];
  return { content: remaining.join("\n"), found: true, userText };
}

export function parseNote(content: string): NoteEntry[] {
  const lines = content.split("\n").map(stripCr);
  return sectionsOf(lines).map((section) => {
    const body = lines.slice(section.start + 1, section.end);
    const entry: NoteEntry = {
      heading: section.heading,
      id: wordId(section.heading),
      definitions: [],
      synonyms: [],
    };
    for (const line of body) {
      const def = DEFINITION_LINE.exec(line);
      if (def) entry.definitions.push({ pos: def[1], text: def[2], dictionary: def[3] });
      const syn = SYNONYM_LINE.exec(line);
      if (syn) entry.synonyms = syn[1].split(", ").filter((s) => s !== "");
      const saved = SAVED_LINE.exec(line);
      if (saved) entry.savedOn = saved[1];
    }
    return entry;
  });
}

export function formatDefinition(d: Definition): string {
  return `- *${d.pos}* — ${oneLine(d.text)} [${d.dictionary}]`;
}

function recordLines(record: WordRecord, cr: string): string[] {
  const groups: string[][] = [];
  if (record.definitions.length > 0) groups.push(record.definitions.map(formatDefinition));
  if (record.synonyms.length > 0) groups.push([`Synonyms: ${record.synonyms.map(oneLine).join(", ")}`]);
  if (record.quote) groups.push(quoteLines(record.quote, ""));
  groups.push([`Saved: ${record.savedOn}`]);

  const out: string[] = [`## ${oneLine(record.heading)}`];
  groups.forEach((group, i) => {
    if (i > 0) out.push("");
    out.push(...group);
  });
  return out.map((l) => l + cr);
}

function quoteLines(quote: Quote, cr: string): string[] {
  const link = quote.sourcePath.replace(/\.md$/, "");
  return [`> ${oneLine(quote.sentence)}${cr}`, `> Source: [[${link}]]${cr}`];
}

// Appends a block at the end of the file, separated from the text above by one blank line.
function appendSection(lines: string[], block: string[], cr: string): string {
  const endsWithNewline = lines[lines.length - 1] === "";
  const body = endsWithNewline ? lines.slice(0, -1) : lines.slice();
  const lastText = body.length > 0 ? stripCr(body[body.length - 1]) : "";
  const separator = body.length > 0 && lastText.trim() !== "" ? [cr] : [];
  const tail = endsWithNewline ? [""] : [];
  return [...body, ...separator, ...block, ...tail].join("\n");
}

function findSection(lines: string[], heading: string): Section | undefined {
  const id = wordId(heading);
  return sectionsOf(lines.map(stripCr)).find((s) => wordId(s.heading) === id) ?? undefined;
}

function sectionsOf(lines: string[]): Section[] {
  const sections: Section[] = [];
  for (let i = 0; i < lines.length; i++) {
    const m = HEADING_LINE.exec(lines[i]);
    if (!m || !lines[i].startsWith("## ")) continue;
    let end = i + 1;
    while (end < lines.length && !SECTION_END.test(lines[end])) end++;
    sections.push({ start: i, end, heading: m[1] });
    i = end - 1;
  }
  return sections;
}

// True when every non-blank line of the section has one of the shapes the plugin writes.
function isPluginWritten(body: string[]): boolean {
  for (let i = 0; i < body.length; i++) {
    const line = body[i];
    if (line.trim() === "") continue;
    if (DEFINITION_SHAPE.test(line) || SYNONYM_LINE.test(line) || SAVED_LINE.test(line)) continue;
    if (QUOTE_LINE.test(line) && i + 1 < body.length && SOURCE_LINE.test(body[i + 1])) {
      i++;
      continue;
    }
    return false;
  }
  return true;
}

function stripCr(line: string): string {
  return line.endsWith("\r") ? line.slice(0, -1) : line;
}

function oneLine(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}
