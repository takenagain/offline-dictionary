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
  it("returns the sentence that holds the selection", () => {
    expect(sentenceAround("It rained all day. I ate ", "ice cream", " after the match! Nobody minded.")).toBe(
      "I ate ice cream after the match!",
    );
  });

  it("uses the selected occurrence when the word appears twice", () => {
    expect(sentenceAround("A dog barked. The ", "dog", " slept.")).toBe("The dog slept.");
  });

  it("collapses whitespace and line breaks in the result", () => {
    expect(sentenceAround("She was\n  ", "self-loathing", "  today.")).toBe("She was self-loathing today.");
  });

  it("does not split at a full stop inside a number or a name", () => {
    expect(sentenceAround("Version 1.5 was ", "fast", " on example.com today. Next.")).toBe(
      "Version 1.5 was fast on example.com today.",
    );
  });

  it("cuts very long text without full stops at a word boundary", () => {
    const words = "lorem ".repeat(200);
    const out = sentenceAround(words, "target", ` ${words}`);
    expect(out).toContain("lorem target lorem");
    expect(out.length).toBeLessThan(650);
    expect(out.startsWith("… lorem")).toBe(true);
    expect(out.endsWith("lorem …")).toBe(true);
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
