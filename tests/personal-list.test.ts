import { describe, expect, it } from "vitest";
import { recordFor } from "../src/personal/summary";
import { visibleEntries } from "../src/personal/list";
import type { DictionaryResult } from "../src/lookup/lookup";
import type { NoteEntry } from "../src/personal/note";

const wiki = (name: string, entries: any[], forms: any[] = []): DictionaryResult => ({
  dictionaryId: name.toLowerCase(),
  dictionaryName: name,
  status: entries.length || forms.length ? "found" : "missing",
  key: "ice cream",
  entries,
  forms,
});

describe("recordFor", () => {
  const results = [
    wiki("Wiktionary (English)", [
      { w: "ice cream", p: "noun", s: [{ d: "a frozen dessert", y: ["gelato"] }, { d: "second sense" }], y: ["frozen dessert"] },
      { w: "ice cream", p: "verb", s: [{ d: "to make cream into ice", y: ["freeze"] }] },
    ]),
    wiki("Second", [{ w: "ice cream", p: "noun", s: [{ d: "other noun" }] }, { w: "ice cream", p: "adj", s: [{ d: "cold" }] }]),
  ];

  it("takes the first sense per part of speech and names each dictionary, max three", () => {
    const r = recordFor("ice cream", results, "2026-12-22");
    expect(r.definitions).toEqual([
      { pos: "noun", text: "a frozen dessert", dictionary: "Wiktionary (English)" },
      { pos: "verb", text: "to make cream into ice", dictionary: "Wiktionary (English)" },
      { pos: "adj", text: "cold", dictionary: "Second" },
    ]);
  });

  it("collects synonyms without repeats, max eight", () => {
    const r = recordFor("ice cream", results, "2026-12-22");
    expect(r.synonyms).toEqual(["frozen dessert", "gelato", "freeze"]);
  });

  it("uses the headword from the entry, and the saved date", () => {
    const r = recordFor("Ice Cream", results, "2026-12-22");
    expect(r.heading).toBe("ice cream");
    expect(r.savedOn).toBe("2026-12-22");
    expect(r.quote).toBeUndefined();
  });

  it("uses the lemma's definitions for a form and keeps the typed word as heading", () => {
    const formResults = [wiki("Wiktionary (English)", [], [{ lemma: "run", entries: [{ w: "run", p: "verb", s: [{ d: "to move quickly" }] }] }])];
    const r = recordFor("ran", formResults, "2026-12-22");
    expect(r.heading).toBe("ran");
    expect(r.definitions).toEqual([{ pos: "verb", text: "to move quickly", dictionary: "Wiktionary (English)" }]);
  });

  it("keeps a quote when a sentence origin is given", () => {
    const r = recordFor("ice cream", results, "2026-12-22", { sentence: "I ate ice cream.", sourcePath: "Notes/Day 1.md" });
    expect(r.quote).toEqual({ sentence: "I ate ice cream.", sourcePath: "Notes/Day 1.md" });
  });

  it("saves a word with no definitions when nothing was found", () => {
    const r = recordFor("zebrafish-ish", [wiki("A", [])], "2026-12-22");
    expect(r.definitions).toEqual([]);
    expect(r.heading).toBe("zebrafish-ish");
  });
});

describe("visibleEntries", () => {
  const entries: NoteEntry[] = [
    { heading: "zebra", id: "zebra", definitions: [], synonyms: [], savedOn: "2026-12-01" },
    { heading: "ice cream", id: "ice cream", definitions: [{ pos: "noun", text: "a frozen dessert", dictionary: "D" }], synonyms: [], savedOn: "2026-12-22" },
    { heading: "Apple", id: "apple", definitions: [], synonyms: [] },
    { heading: "dog", id: "dog", definitions: [{ pos: "noun", text: "a domestic animal", dictionary: "D" }], synonyms: [], savedOn: "2026-11-30" },
  ];

  it("sorts newest first, undated last", () => {
    expect(visibleEntries(entries, "", "newest").map((e) => e.heading)).toEqual(["ice cream", "zebra", "dog", "Apple"]);
  });

  it("sorts A to Z ignoring case", () => {
    expect(visibleEntries(entries, "", "az").map((e) => e.heading)).toEqual(["Apple", "dog", "ice cream", "zebra"]);
  });

  it("filters on the word or its definition text, ignoring case", () => {
    expect(visibleEntries(entries, "DESSERT", "az").map((e) => e.heading)).toEqual(["ice cream"]);
    expect(visibleEntries(entries, "pp", "az").map((e) => e.heading)).toEqual(["Apple"]);
  });
});
