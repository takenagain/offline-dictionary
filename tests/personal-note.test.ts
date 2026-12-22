import { describe, expect, it } from "vitest";
import { addWord, parseNote, removeWord, type WordRecord } from "../src/personal/note";

const ice: WordRecord = {
  heading: "ice cream",
  definitions: [{ pos: "noun", text: "a frozen dessert", dictionary: "Wiktionary (English)" }],
  synonyms: ["gelato", "frozen dessert"],
  quote: { sentence: "I ate ice cream after the match.", sourcePath: "Notes/Day 1.md" },
  savedOn: "2026-12-22",
};

const userNote = [
  "# My words",
  "",
  "I keep these for the essay. Do not reorder.",
  "",
  "## ice cream",
  "- *noun* — a frozen dessert [Wiktionary (English)]",
  "",
  "Synonyms: gelato, frozen dessert",
  "",
  "> I ate ice cream after the match.",
  "> Source: [[Notes/Day 1]]",
  "",
  "Saved: 2026-12-22",
  "",
  "My own note: this one is important, keep it.",
  "",
  "## Thoughts",
  "Nothing here is a word entry, but it stays.",
  "",
].join("\n");

describe("addWord", () => {
  it("adds a section with definitions, synonyms, quote and saved date to an empty note", () => {
    const r = addWord("", ice);
    expect(r.changed).toBe(true);
    expect(r.content).toBe(
      [
        "## ice cream",
        "- *noun* — a frozen dessert [Wiktionary (English)]",
        "",
        "Synonyms: gelato, frozen dessert",
        "",
        "> I ate ice cream after the match.",
        "> Source: [[Notes/Day 1]]",
        "",
        "Saved: 2026-12-22",
        "",
      ].join("\n"),
    );
  });

  it("appends a new section and leaves all existing text byte for byte", () => {
    const before = "# Title\n\nSome text the user wrote.  \n";
    const r = addWord(before, { ...ice, quote: undefined, synonyms: [] });
    expect(r.content.startsWith(before)).toBe(true);
    expect(r.content).toBe(before + "\n## ice cream\n- *noun* — a frozen dessert [Wiktionary (English)]\n\nSaved: 2026-12-22\n");
  });

  it("keeps CRLF line endings in a CRLF note", () => {
    const before = "# Title\r\n\r\nText.\r\n";
    const r = addWord(before, { ...ice, quote: undefined, synonyms: [] });
    expect(r.content.startsWith(before)).toBe(true);
    expect(r.content).not.toMatch(/[^\r]\n/);
  });

  it("adds a new quote to an existing word without duplicating the heading", () => {
    const r = addWord(userNote, {
      ...ice,
      quote: { sentence: "The ice cream melted fast.", sourcePath: "Journal/Sunday.md" },
    });
    expect(r.changed).toBe(true);
    expect(r.content.match(/^## ice cream$/gm)).toHaveLength(1);
    expect(r.content).toContain("> The ice cream melted fast.\n> Source: [[Journal/Sunday]]");
    expect(r.content).toContain("> I ate ice cream after the match.\n> Source: [[Notes/Day 1]]");
    expect(r.content.startsWith("# My words\n\nI keep these for the essay. Do not reorder.\n\n## ice cream\n")).toBe(true);
    expect(r.content.endsWith("## Thoughts\nNothing here is a word entry, but it stays.\n")).toBe(true);
  });

  it("does nothing when the same sentence is already quoted", () => {
    const r = addWord(userNote, ice);
    expect(r.changed).toBe(false);
    expect(r.content).toBe(userNote);
  });

  it("does nothing for a searched word (no quote) that already has a section", () => {
    const r = addWord(userNote, { ...ice, quote: undefined });
    expect(r.changed).toBe(false);
    expect(r.content).toBe(userNote);
  });

  it("matches headings by word, so a hyphen and a space are the same word", () => {
    const note = "## self-loathing\n- *noun* — contempt [Wiktionary (English)]\n";
    const r = addWord(note, { ...ice, heading: "self loathing", definitions: [], synonyms: [], quote: { sentence: "x y", sourcePath: "a.md" } });
    expect(r.content.match(/^## /gm)).toHaveLength(1);
    expect(r.content).toContain("> x y");
  });
});

describe("removeWord", () => {
  it("removes only the target section and keeps the rest byte for byte", () => {
    const note = addWord(userNote, { ...ice, heading: "in spite of", definitions: [], synonyms: [], quote: undefined, savedOn: "2026-12-23" }).content;
    const r = removeWord(note, "in spite of");
    expect(r.found).toBe(true);
    expect(r.content).toBe(userNote);
  });

  it("reports userText when the section contains text the plugin did not write", () => {
    const r = removeWord(userNote, "ice cream");
    expect(r.found).toBe(true);
    expect(r.userText).toBe(true);
    expect(r.content).not.toContain("## ice cream");
    expect(r.content).toContain("## Thoughts");
    // The user line sits inside the section, so the caller must confirm before it writes this result.
    expect(r.content).not.toContain("My own note: this one is important, keep it.");
  });

  it("reports no user text for a section the plugin wrote", () => {
    const note = addWord("", ice).content + "\n## Other\nHand written.\n";
    const r = removeWord(note, "ice cream");
    expect(r.userText).toBe(false);
    expect(r.content).toBe("## Other\nHand written.\n");
  });

  it("does not touch a note when the word is absent", () => {
    const r = removeWord(userNote, "zebra");
    expect(r).toEqual({ content: userNote, found: false, userText: false });
  });

  it("removes a section that is the last thing in the file", () => {
    const note = "# T\n\n" + addWord("", ice).content;
    expect(removeWord(note, "ice cream").content).toBe("# T\n");
  });
});

describe("parseNote", () => {
  it("lists every level-2 heading with its definitions, synonyms and saved date", () => {
    const entries = parseNote(userNote);
    expect(entries.map((e) => e.heading)).toEqual(["ice cream", "Thoughts"]);
    expect(entries[0]).toMatchObject({
      id: "ice cream",
      savedOn: "2026-12-22",
      synonyms: ["gelato", "frozen dessert"],
      definitions: [{ pos: "noun", text: "a frozen dessert", dictionary: "Wiktionary (English)" }],
    });
    expect(entries[1].savedOn).toBeUndefined();
  });

  it("does not read the level-1 title as an entry", () => {
    expect(parseNote("# Only a title\n")).toEqual([]);
  });
});
