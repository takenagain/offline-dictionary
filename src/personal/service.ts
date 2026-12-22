import { App, TFile, normalizePath } from "obsidian";
import { confirmDialog } from "../modals";
import type { DictionaryResult } from "../lookup/lookup";
import { addWord, parseNote, removeWord, wordId, type NoteEntry, type Quote } from "./note";
import { recordFor } from "./summary";

export interface Origin {
  sentence: string;
  sourcePath: string;
}

export type RemoveOutcome = "removed" | "cancelled" | "missing";

// Reads and writes the personal dictionary note. Every write goes through vault.process and only touches one section.
export class PersonalDictionary {
  constructor(
    private readonly app: App,
    private readonly pathOf: () => string,
  ) {}

  get path(): string {
    return normalizePath(this.pathOf());
  }

  async entries(): Promise<NoteEntry[]> {
    const file = this.existingFile();
    return file ? parseNote(await this.app.vault.read(file)) : [];
  }

  async savedIds(): Promise<Set<string>> {
    return new Set((await this.entries()).map((e) => e.id));
  }

  async save(query: string, results: DictionaryResult[], origin: Origin | null): Promise<void> {
    const quote: Quote | undefined = origin ? { sentence: origin.sentence, sourcePath: origin.sourcePath } : undefined;
    const record = recordFor(query, results, todayIso(), quote);
    const file = await this.ensureFile();
    await this.app.vault.process(file, (data) => addWord(data, record).content);
  }

  async remove(heading: string): Promise<RemoveOutcome> {
    const file = this.existingFile();
    if (!file) return "missing";
    const probe = removeWord(await this.app.vault.read(file), heading);
    if (!probe.found) return "missing";
    if (probe.userText) {
      const ok = await confirmDialog(
        this.app,
        "Remove saved word?",
        `The section "${heading}" holds text you wrote. Removing it deletes that text too.`,
        "Remove",
      );
      if (!ok) return "cancelled";
    }
    await this.app.vault.process(file, (data) => removeWord(data, heading).content);
    return "removed";
  }

  isSameWord(a: string, b: string): boolean {
    return wordId(a) === wordId(b);
  }

  private existingFile(): TFile | undefined {
    const f = this.app.vault.getAbstractFileByPath(this.path);
    return f instanceof TFile ? f : undefined;
  }

  private async ensureFile(): Promise<TFile> {
    const existing = this.existingFile();
    if (existing) return existing;
    const path = this.path;
    const slash = path.lastIndexOf("/");
    if (slash > 0) await this.ensureFolder(path.slice(0, slash));
    return this.app.vault.create(path, "");
  }

  private async ensureFolder(path: string): Promise<void> {
    if (this.app.vault.getAbstractFileByPath(path)) return;
    const slash = path.lastIndexOf("/");
    if (slash > 0) await this.ensureFolder(path.slice(0, slash));
    await this.app.vault.createFolder(path);
  }
}

export function todayIso(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
