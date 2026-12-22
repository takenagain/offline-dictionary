import { describe, expect, it } from "vitest";
import { candidateKeys } from "../src/pack/candidates";

describe("candidateKeys", () => {
  it("starts with the exact normalised key", () => {
    expect(candidateKeys("  Ran ")[0]).toBe("ran");
  });

  it("returns nothing for blank input", () => {
    expect(candidateKeys("   ")).toEqual([]);
  });

  it("strips outer punctuation after the exact key", () => {
    const keys = candidateKeys("(ice cream).");
    expect(keys[0]).toBe("(ice cream).");
    expect(keys[1]).toBe("ice cream");
  });

  it("removes a possessive 's and a plural possessive apostrophe", () => {
    expect(candidateKeys("dog's")).toContain("dog");
    expect(candidateKeys("dogs'")).toContain("dogs");
  });

  it("offers hyphen, space and joined variants of a multi-word key", () => {
    const keys = candidateKeys("self loathing");
    expect(keys).toContain("self-loathing");
    expect(keys).toContain("selfloathing");
    const hyphenated = candidateKeys("self-loathing");
    expect(hyphenated).toContain("self loathing");
    expect(hyphenated).toContain("selfloathing");
  });

  it("puts all punctuation and possessive steps before separator variants", () => {
    const keys = candidateKeys("in spite of.");
    expect(keys.indexOf("in spite of")).toBeLessThan(keys.indexOf("in-spite-of"));
  });

  it("tries diacritic folding last", () => {
    const keys = candidateKeys("Café");
    expect(keys[0]).toBe("café");
    expect(keys).toContain("cafe");
    expect(keys.indexOf("cafe")).toBe(keys.length - 1);
  });

  it("never repeats a candidate", () => {
    const keys = candidateKeys("ice cream");
    expect(new Set(keys).size).toBe(keys.length);
  });
});
