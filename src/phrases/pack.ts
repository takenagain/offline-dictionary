import init, { PhraseEngine } from "./wasm/phrase.js";

// The search itself is Rust (crates/phrase-core). This file starts it and hands it the files that it asks for.
// The plugin and the website both use it. No Obsidian import.

export interface PhraseHit {
  id: number;
  author: string;
  text: string;
  // Start and end of the match in the text.
  range: [number, number];
  source: string;
  // Only in a pack whose authors have a page and whose sentences can have different licences.
  profile?: string;
  license?: string;
  licenseUrl?: string;
}

export interface PhraseCredit {
  attribution: string;
  license: string;
  licenseUrl: string;
}

export type PhraseAnswer = { total: number; hits: PhraseHit[]; credit: PhraseCredit } | { error: string };
export type ReadFile = (name: string) => Promise<Uint8Array>;

export interface CreditLink {
  text: string;
  href: string;
  label?: string;
}

// The links that must stand beside a sentence. The licence of the whole pack stands below the list, see PhraseCredit.
export function creditLinks({ author, source, profile, license, licenseUrl }: PhraseHit): CreditLink[] {
  if (profile === undefined) return [{ text: author, href: source, label: `Sentence by ${author}` }];
  const links: CreditLink[] = [
    { text: author, href: profile, label: `Profile of ${author}` },
    { text: "post", href: source, label: `The post by ${author}` },
  ];
  if (license !== undefined && licenseUrl !== undefined) links.push({ text: license, href: licenseUrl });
  return links;
}

// iOS and iPadOS have no WebAssembly in Lockdown Mode.
export class NoWebAssemblyError extends Error {}

export class PhrasePack {
  // One search at a time: another one could push out the files that this one waits for.
  private last: Promise<unknown> = Promise.resolve();

  private constructor(
    private readonly engine: PhraseEngine,
    private readonly read: ReadFile,
  ) {}

  // cacheBytes: unpacked data that stays in memory between searches. Throws when the manifest is damaged.
  static async open(wasm: Uint8Array<ArrayBuffer>, read: ReadFile, cacheBytes: number): Promise<PhrasePack> {
    if (typeof WebAssembly === "undefined") throw new NoWebAssemblyError("WebAssembly is not available");
    try {
      await init({ module_or_path: wasm });
    } catch (err) {
      throw new NoWebAssemblyError(`WebAssembly did not start: ${String(err)}`);
    }
    return new PhrasePack(new PhraseEngine(await read("manifest.json"), cacheBytes), read);
  }

  // Throws when a file of the pack is missing or damaged.
  search(query: string, limit: number, offset: number): Promise<PhraseAnswer> {
    return this.queue(async () => {
      for (;;) {
        const step = JSON.parse(this.engine.search(query, limit, offset)) as PhraseAnswer | { need: string[] };
        if (!("need" in step)) return step;
        const files = await Promise.all(step.need.map((name) => this.read(name)));
        step.need.forEach((name, i) => this.engine.put(name, files[i]));
      }
    });
  }

  // Throws when the bytes are not this file of this pack.
  check(name: string, bytes: Uint8Array): void {
    this.engine.check(name, bytes);
  }

  // Lets the cached data go. The next search reads it again.
  clear(): void {
    void this.queue(async () => this.engine.clear());
  }

  close(): void {
    void this.queue(async () => this.engine.free());
  }

  private queue<T>(work: () => Promise<T>): Promise<T> {
    const result = this.last.then(work);
    this.last = result.catch(() => undefined);
    return result;
  }
}
