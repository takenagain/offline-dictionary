import { describe, expect, it } from "vitest";
import { normaliseKey } from "../src/pack/normalise";

describe("normaliseKey", () => {
  it("lowercases and trims", () => {
    expect(normaliseKey("  Self-Loathing  ")).toBe("self-loathing");
  });

  it("collapses runs of whitespace to one space", () => {
    expect(normaliseKey("ice \t cream\n")).toBe("ice cream");
  });

  it("turns curly apostrophes into straight ones", () => {
    expect(normaliseKey("Dog\u2019s")).toBe("dog's");
    expect(normaliseKey("\u2018tis")).toBe("'tis");
    expect(normaliseKey("rock\u02bcn\u02bcroll")).toBe("rock'n'roll");
  });

  it("turns Unicode hyphens into ASCII hyphen-minus", () => {
    expect(normaliseKey("self\u2010loathing")).toBe("self-loathing");
    expect(normaliseKey("in\u2011spite")).toBe("in-spite");
  });

  it("composes to NFC", () => {
    expect(normaliseKey("cafe\u0301")).toBe("caf\u00e9");
  });

  it("keeps diacritics (folding is a separate, pack-checked step)", () => {
    expect(normaliseKey("Café")).toBe("café");
  });
});
