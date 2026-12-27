import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PHRASE_SOURCES } from "../src/phrases/format";
import { creditLinks, NoWebAssemblyError } from "../src/phrases/pack";
import { PhraseStore } from "../src/phrases/store";
import { openPhraseZip } from "../src/phrases/zip";
import { buildPhrasePack, buildWorkplacePack, MemoryAdapter, phraseWasm, zipOf } from "./helpers/phrase-fixture";

const december = buildPhrasePack("2026-12-26");
const january = buildPhrasePack("2027-01-02", ["Please enjoy your time off at the sea."]);
const work = buildWorkplacePack("2024-04-06", december);
const [tatoeba, workplace] = PHRASE_SOURCES;
const ROOT = "plugin/phrases/tatoeba-en";

let adapter: MemoryAdapter;
let store: PhraseStore;

beforeEach(() => {
  adapter = new MemoryAdapter();
  store = new PhraseStore(tatoeba, adapter.asDataAdapter(), "plugin", phraseWasm);
});

afterEach(() => {
  store.close();
  vi.unstubAllGlobals();
});

const install = (files: Record<string, Uint8Array>): Promise<void> => store.install(openPhraseZip(zipOf(files)));

async function total(query: string): Promise<number> {
  const answer = await store.search(query, 10, 0);
  if ("error" in answer) throw new Error(answer.error);
  return answer.total;
}

describe("a phrase pack in the vault", () => {
  it("is absent at first, and that is not an error", async () => {
    await store.scan();
    expect(store.status).toBe("absent");
    await expect(store.search("time off", 10, 0)).rejects.toThrow();
  });

  it("answers with the match, the author, the source and the licence", async () => {
    await install(december);
    expect(store.status).toBe("ready");
    const answer = await store.search("enjoy your time off", 10, 0);
    if ("error" in answer) throw new Error(answer.error);
    expect(answer.total).toBe(2);
    const hit = answer.hits[0];
    expect(hit.text.slice(...hit.range).toLowerCase()).toBe("enjoy your time off");
    expect(hit.author).toBe("ann");
    expect(hit.source).toBe(`https://tatoeba.org/en/sentences/show/${hit.id}`);
    expect(answer.credit.license).toBe("CC BY 2.0 FR");
  });

  it("does not count a sentence that ends where a wildcard needs a word", async () => {
    await install(december);
    expect(await total("enjoy your")).toBe(3);
    expect(await total("enjoy your *")).toBe(2);
  });

  it("explains a phrase that cannot be searched", async () => {
    await install(december);
    expect(await store.search("* *", 10, 0)).toEqual({ error: "Type at least one word." });
  });

  it("answers searches that run at the same time", async () => {
    await install(december);
    const queries = ["enjoy your", "time off", "did you *", "zebra"];
    expect(await Promise.all([...queries, ...queries].map(total))).toEqual([3, 2, 1, 0, 3, 2, 1, 0]);
  });

  it("is found after sync brought it, and is incomplete until the last file is there", async () => {
    await install(december);
    const last = adapter.files.get(`${ROOT}/2026-12-26/s0.bin`)!;
    adapter.files.delete(`${ROOT}/2026-12-26/s0.bin`);
    const other = new PhraseStore(tatoeba, adapter.asDataAdapter(), "plugin", phraseWasm);
    await other.scan();
    expect(other.status).toBe("incomplete");
    adapter.files.set(`${ROOT}/2026-12-26/s0.bin`, last);
    await other.scan();
    expect(other.status).toBe("ready");
    other.close();
  });

  it("refuses a damaged file and answers again once it is repaired", async () => {
    await install(december);
    const path = `${ROOT}/2026-12-26/users.bin`;
    adapter.files.set(path, january["s0.bin"]);
    await expect(total("time off")).rejects.toThrow(/users.bin is damaged/);
    await install(december);
    expect(await total("time off")).toBe(2);
  });

  it("goes away completely", async () => {
    await install(december);
    await store.remove();
    expect(store.status).toBe("absent");
    expect(adapter.files.size).toBe(0);
  });
});

describe("two sources", () => {
  let second: PhraseStore;
  beforeEach(() => {
    second = new PhraseStore(workplace, adapter.asDataAdapter(), "plugin", phraseWasm);
  });
  afterEach(() => second.close());

  it("answer at the same time, each from its own pack", async () => {
    await install(december);
    await second.install(openPhraseZip(zipOf(work)));
    const ask = (): Promise<unknown> => Promise.all([store, second].map(async (s) => await s.search("time off", 10, 0)));
    for (let i = 0; i < 3; i++) expect(await ask()).toMatchObject([{ total: 2 }, { total: 1 }]);
  });

  it("credit each sentence the way its licence asks", async () => {
    await install(december);
    await second.install(openPhraseZip(zipOf(work)));
    const links = async (s: PhraseStore): Promise<string[][]> => {
      const answer = await s.search("time off", 1, 0);
      if ("error" in answer) throw new Error(answer.error);
      return creditLinks(answer.hits[0]).map(({ text, href }) => [text, href]);
    };
    expect(await links(store)).toEqual([["ann", expect.stringMatching(/^https:\/\/tatoeba\.org\/en\/sentences\/show\/\d$/)]]);
    expect(await links(second)).toEqual([
      ["Cat", "https://workplace.stackexchange.com/users/70"],
      ["post", "https://workplace.stackexchange.com/a/7"],
      ["CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/3.0/"],
    ]);
  });

  it("do not need each other", async () => {
    await second.install(openPhraseZip(zipOf(work)));
    await store.scan();
    expect([store.status, second.status]).toEqual(["absent", "ready"]);
    await install(december);
    await second.remove();
    await store.scan();
    expect([store.status, second.status]).toEqual(["ready", "absent"]);
    expect(await total("time off")).toBe(2);
    await expect(second.install(openPhraseZip(zipOf(december)))).rejects.toThrow(/not a pack of Workplace/);
    expect(second.status).toBe("absent");
  });
});

describe("installing", () => {
  it("replaces the version before it", async () => {
    await install(december);
    await install(january);
    expect(await total("enjoy your time off")).toBe(3);
    expect([...adapter.files.keys()].every((p) => p.startsWith(`${ROOT}/2027-01-02/`))).toBe(true);
  });

  it("keeps the old version when it is interrupted, and finishes on the next try", async () => {
    await install(december);
    adapter.writesLeft = 2;
    await expect(install(january)).rejects.toThrow("ENOSPC");
    await store.scan();
    expect(store.manifest?.version).toBe("2026-12-26");
    expect(await total("enjoy your time off")).toBe(2);

    adapter.writesLeft = Infinity;
    adapter.writes = 0;
    await install(january);
    expect(adapter.writes).toBe(Object.keys(january).length - 2);
    expect(await total("enjoy your time off")).toBe(3);
  });

  it("writes nothing when a file is damaged", async () => {
    const bad = january["s0.bin"].slice();
    bad[20] ^= 1;
    await expect(install({ ...january, "s0.bin": bad })).rejects.toThrow(/s0.bin is damaged/);
    // A sound file of another version is damage too.
    await expect(install({ ...january, "s0.bin": december["s0.bin"] })).rejects.toThrow(/s0.bin is damaged/);
    expect(adapter.files.size).toBe(0);
  });

  it("refuses a zip with other files, missing files or no pack in it", () => {
    const text = new TextEncoder().encode("{}");
    const short = Object.fromEntries(Object.entries(december).filter(([name]) => name !== "users.bin"));
    expect(() => openPhraseZip(zipOf({ ...december, "../main.js": text }))).toThrow(/unexpected file/);
    expect(() => openPhraseZip(zipOf(short))).toThrow(/no users.bin/);
    expect(() => openPhraseZip(zipOf({ "manifest.json": text }))).toThrow(/not a phrase pack/);
    expect(() => openPhraseZip(zipOf({ ...december, "s0.bin": new Uint8Array(9 << 20) }))).toThrow(/too large/);
    expect(() => openPhraseZip(text)).toThrow(/not a valid zip/);
  });
});

describe("without WebAssembly", () => {
  it("says so, and writes nothing", async () => {
    await install(december);
    const written = adapter.writes;
    vi.stubGlobal("WebAssembly", undefined);
    store.close();
    await expect(total("time off")).rejects.toThrow(NoWebAssemblyError);
    await expect(install(january)).rejects.toThrow(NoWebAssemblyError);
    expect(adapter.writes).toBe(written);
    await store.scan();
    expect(store.status).toBe("ready");
  });

  it("says so when it cannot start", async () => {
    vi.resetModules();
    const fresh = await import("../src/phrases/store");
    const { NoWebAssemblyError: FreshError } = await import("../src/phrases/pack");
    await install(december);
    const broken = new fresh.PhraseStore(tatoeba, adapter.asDataAdapter(), "plugin", new Uint8Array([1, 2, 3]));
    await broken.scan();
    await expect(broken.search("time off", 10, 0)).rejects.toThrow(FreshError);
  });
});
