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
  it("lists the exact match first, then words with more senses across dictionaries, then shorter keys, without duplicates", async () => {
    const dup = packOf("dup", "Dup", [{ k: "hell" }, { k: "help", e: [entry("help", "x")] }, { k: "helpful", e: [entry("helpful", "y")] }], 2);
    const exact = await suggest([en, dup], "help");
    expect(exact).toEqual(["help", "helpful"]);
    const prefix = await suggest([en, dup], "hel");
    expect(prefix).toEqual(["help", "held", "hello", "helpful", "hell"]);
    expect(new Set(prefix).size).toBe(prefix.length);
  });

  it("treats a space and a hyphen as interchangeable while typing", async () => {
    expect(await suggest([en], "self lo")).toEqual(["self-loathing"]);
    expect(await suggest([en], "self-lo")).toEqual(["self-loathing"]);
  });

  it("puts words with many senses before obscure short keys", async () => {
    const senses = (n: number) => Array.from({ length: n }, (_, i) => ({ d: `sense ${i}` }));
    const real = packOf("real", "Real", [
      { k: "co", e: [{ w: "co", p: "noun", s: senses(1) }] },
      { k: "co$", e: [{ w: "CO$", p: "noun", s: senses(1) }] },
      { k: "coa", f: ["co"] },
      { k: "come", e: [{ w: "come", p: "verb", s: senses(20) }, { w: "come", p: "noun", s: senses(2) }] },
      { k: "cost", e: [{ w: "cost", p: "noun", s: senses(5) }] },
    ]);
    expect(await suggest([real], "co")).toEqual(["co", "come", "cost", "co$", "coa"]);
  });

  it("does not let a place name with many senses outrank a common word", async () => {
    const senses = (n: number) => Array.from({ length: n }, (_, i) => ({ d: `sense ${i}` }));
    const names = packOf("names", "Names", [
      { k: "corinth", e: [{ w: "Corinth", p: "proper noun", s: senses(51) }] },
      { k: "cook", e: [{ w: "cook", p: "verb", s: senses(6) }] },
    ]);
    expect(await suggest([names], "co")).toEqual(["cook", "corinth"]);
  });

  it("finds a common word that sorts after hundreds of other keys", async () => {
    const filler = Array.from({ length: 600 }, (_, i) => ({ k: `he${String(i).padStart(4, "0")}`, e: [entry("x", "rare")] }));
    const big = packOf("big", "Big", [...filler, { k: "help", e: [{ w: "help", p: "verb", s: [{ d: "a" }, { d: "b" }] }] }], 100);
    expect((await suggest([big], "he"))[0]).toBe("help");
  });

  it("returns at most 20 suggestions", async () => {
    const many = packOf("many", "Many", Array.from({ length: 50 }, (_, i) => ({ k: `zz${String(i).padStart(2, "0")}` })), 7);
    expect(await suggest([many], "zz")).toHaveLength(20);
  });

  it("stops reading blocks once the search is out of date", async () => {
    const read: string[] = [];
    const built = buildPack("many", Array.from({ length: 30 }, (_, i) => ({ k: `zz${String(i).padStart(2, "0")}` })), 5);
    const pack = new Pack(built.manifest, async (file) => (read.push(file), built.files.get(file)!), new LruCache(8));
    expect(await suggest([pack, pack], "zz", () => read.length >= 2)).toEqual([]);
    expect(read).toEqual(["b0000.json.gz", "b0001.json.gz"]);
  });

  it("returns nothing for a blank query", async () => {
    expect(await suggest([en], "   ")).toEqual([]);
  });
});
