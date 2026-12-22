import { describe, expect, it } from "vitest";
import { buildPack, entry } from "./helpers/pack-fixture";
import { Pack, PackIncompleteError } from "../src/pack/pack";
import { LruCache } from "../src/pack/lru";
import { lookupAll, lookupPack, nothingFoundHints } from "../src/lookup/lookup";
import { suggest } from "../src/lookup/suggest";

function packOf(id: string, name: string, records: any[], perBlock = 3, drop: string[] = []) {
  const built = buildPack(id, records, perBlock, { name });
  for (const f of drop) built.files.delete(f);
  const loader = async (file: string) => {
    const bytes = built.files.get(file);
    if (!bytes) throw new Error("missing " + file);
    return bytes;
  };
  return new Pack(built.manifest, loader, new LruCache(8));
}

const en = packOf("wiktionary-en", "Wiktionary (English)", [
  { k: "ice cream", e: [entry("ice cream", "a frozen dessert")] },
  { k: "self-loathing", e: [entry("self-loathing", "contempt for oneself", "noun")] },
  { k: "in spite of", e: [{ w: "in spite of", p: "preposition", s: [{ d: "notwithstanding", t: ["formal"], x: ["In spite of the rain"], y: ["despite"] }] }] },
  { k: "run", e: [entry("run", "to move quickly", "verb")], f: [] },
  { k: "ran", f: ["run"] },
  { k: "cafe", e: [entry("café", "a small restaurant")] },
  { k: "dog", e: [entry("dog", "a domestic animal")] },
  { k: "hello", e: [entry("hello", "a greeting", "interjection")] },
  { k: "help", e: [entry("help", "assistance", "noun")] },
  { k: "held", e: [entry("held", "past of hold", "verb")] },
]);

const fr = packOf("wiktionary-fr", "Wiktionnaire (français)", [
  { k: "chat", e: [entry("chat", "animal domestique", "nom")] },
]);

const broken = packOf("wiktionary-de", "Wiktionary (Deutsch)", [
  { k: "hund", e: [entry("hund", "Haustier", "Substantiv")] },
], 1, ["b0000.json.gz"]);

describe("lookupPack", () => {
  it("finds an exact key", async () => {
    const r = await lookupPack(en, "ice cream");
    expect(r.status).toBe("found");
    expect(r.key).toBe("ice cream");
    expect(r.entries[0].s[0].d).toBe("a frozen dessert");
  });

  it("finds hyphenated and space-separated variants of each other", async () => {
    expect((await lookupPack(en, "self loathing")).key).toBe("self-loathing");
    expect((await lookupPack(en, "self\u2013loathing")).status).toBe("missing");
    expect((await lookupPack(en, "self\u2010loathing")).key).toBe("self-loathing");
  });

  it("strips outer punctuation and a possessive", async () => {
    expect((await lookupPack(en, "(dog)!")).key).toBe("dog");
    expect((await lookupPack(en, "dog's")).key).toBe("dog");
  });

  it("follows an inflected form to its lemma and returns the lemma's entry", async () => {
    const r = await lookupPack(en, "ran");
    expect(r.status).toBe("found");
    expect(r.entries).toEqual([]);
    expect(r.forms).toHaveLength(1);
    expect(r.forms[0].lemma).toBe("run");
    expect(r.forms[0].entries[0].s[0].d).toBe("to move quickly");
  });

  it("folds diacritics only when the pack has the folded key", async () => {
    expect((await lookupPack(en, "café")).key).toBe("cafe");
    expect((await lookupPack(fr, "café")).status).toBe("missing");
  });

  it("reports missing for an unknown word and keeps the dictionary name", async () => {
    const r = await lookupPack(en, "zzyzx");
    expect(r).toMatchObject({ status: "missing", dictionaryId: "wiktionary-en", dictionaryName: "Wiktionary (English)" });
  });

  it("reports incomplete instead of throwing when a block is missing", async () => {
    const r = await lookupPack(broken, "hund");
    expect(r.status).toBe("incomplete");
    expect(r.message).toMatch(/Still syncing or incomplete/);
  });
});

describe("lookupAll", () => {
  it("returns one section per dictionary in the order given", async () => {
    const results = await lookupAll([fr, en], "dog");
    expect(results.map((r) => r.dictionaryName)).toEqual(["Wiktionnaire (français)", "Wiktionary (English)"]);
    expect(results.map((r) => r.status)).toEqual(["missing", "found"]);
  });

  it("keeps the other dictionaries working when one is incomplete", async () => {
    const results = await lookupAll([broken, en], "dog");
    expect(results.map((r) => r.status)).toEqual(["incomplete", "found"]);
  });

  it("surfaces PackIncompleteError from the pack itself, so callers can tell it apart", async () => {
    await expect(broken.getRecord("hund")).rejects.toBeInstanceOf(PackIncompleteError);
  });
});

describe("nothingFoundHints", () => {
  it("offers each word of a phrase that was not found", async () => {
    const results = await lookupAll([en], "bright sunshine  today.");
    expect(nothingFoundHints("bright sunshine  today.", results)).toEqual({
      kind: "words",
      words: ["bright", "sunshine", "today"],
    });
  });

  it("offers a nearby prefix for a single unknown word", async () => {
    const results = await lookupAll([en], "helo");
    expect(nothingFoundHints("helo", results)).toEqual({ kind: "nearby", prefix: "hel" });
  });

  it("offers nothing when something was found", async () => {
    const results = await lookupAll([en], "dog");
    expect(nothingFoundHints("dog", results)).toBeNull();
  });
});

describe("suggest", () => {
  it("lists the exact match first, then shorter keys, across dictionaries without duplicates", async () => {
    const dup = packOf("dup", "Dup", [{ k: "hell" }, { k: "help", e: [entry("help", "x")] }, { k: "helpful", e: [entry("helpful", "y")] }], 2);
    const exact = await suggest([en, dup], "help");
    expect(exact).toEqual(["help", "helpful"]);
    const prefix = await suggest([en, dup], "hel");
    expect(prefix).toEqual(["held", "hell", "help", "hello", "helpful"]);
    expect(new Set(prefix).size).toBe(prefix.length);
  });

  it("treats a space and a hyphen as interchangeable while typing", async () => {
    expect(await suggest([en], "self lo")).toEqual(["self-loathing"]);
    expect(await suggest([en], "self-lo")).toEqual(["self-loathing"]);
  });

  it("returns at most 20 suggestions", async () => {
    const many = packOf("many", "Many", Array.from({ length: 50 }, (_, i) => ({ k: `zz${String(i).padStart(2, "0")}` })), 7);
    expect(await suggest([many], "zz")).toHaveLength(20);
  });

  it("returns nothing for a blank query", async () => {
    expect(await suggest([en], "   ")).toEqual([]);
  });
});
