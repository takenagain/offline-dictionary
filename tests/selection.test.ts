import { describe, expect, it } from "vitest";
import { cleanSelection, sentenceAround, wordAt } from "../src/lookup/selection";

describe("cleanSelection", () => {
  it("accepts one to six words and trims them", () => {
    expect(cleanSelection("  dog  ")).toBe("dog");
    expect(cleanSelection("in spite of")).toBe("in spite of");
    expect(cleanSelection("a b c d e f")).toBe("a b c d e f");
  });

  it("rejects seven or more words", () => {
    expect(cleanSelection("a b c d e f g")).toBeNull();
  });

  it("rejects multi-line selections", () => {
    expect(cleanSelection("ice\ncream")).toBeNull();
    expect(cleanSelection("ice\r\ncream")).toBeNull();
  });

  it("rejects selections longer than 80 characters", () => {
    expect(cleanSelection("x".repeat(80))).toBe("x".repeat(80));
    expect(cleanSelection("x".repeat(81))).toBeNull();
  });

  it("rejects blank selections and selections with no letters", () => {
    expect(cleanSelection("   ")).toBeNull();
    expect(cleanSelection("12 + 3 = 15")).toBeNull();
    expect(cleanSelection("—")).toBeNull();
  });

  it("keeps non-English letters", () => {
    expect(cleanSelection("café au lait")).toBe("café au lait");
  });
});

describe("sentenceAround", () => {
  it("returns the sentence that contains the selection", () => {
    const para = "It rained all day. I ate ice cream after the match! Nobody minded.";
    expect(sentenceAround(para, "ice cream")).toBe("I ate ice cream after the match!");
  });

  it("collapses whitespace and line breaks in the result", () => {
    expect(sentenceAround("She was\n  self-loathing  today.", "self-loathing")).toBe("She was self-loathing today.");
  });

  it("falls back to the whole block when no sentence contains the selection", () => {
    expect(sentenceAround("Plain text here", "missing")).toBe("Plain text here");
  });
});

describe("wordAt", () => {
  it("returns the word under the cursor", () => {
    expect(wordAt("The cat sat.", 5)).toBe("cat");
    expect(wordAt("The cat sat.", 4)).toBe("cat");
  });

  it("keeps hyphens and inner apostrophes, drops outer punctuation", () => {
    expect(wordAt("a self-loathing mood", 4)).toBe("self-loathing");
    expect(wordAt("the dog's bowl", 6)).toBe("dog's");
    expect(wordAt("'quoted' word", 2)).toBe("quoted");
  });

  it("returns null between words", () => {
    expect(wordAt("a   b", 2)).toBeNull();
  });
});
