import { describe, expect, it } from "vitest";
import { mergeData, reconcilePacks, DEFAULT_CATALOGUE_URL } from "../src/data";

describe("mergeData", () => {
  it("fills every missing field with its default", () => {
    const d = mergeData({});
    expect(d.settings).toEqual({
      lookupHighlights: true,
      personalPath: "Personal dictionary.md",
      catalogueUrl: DEFAULT_CATALOGUE_URL,
      autoCheckUpdates: false,
    });
    expect(d.packs).toEqual({});
    expect(d.order).toEqual([]);
    expect(d.lastCatalogueCheck).toBe(0);
  });

  it("keeps saved values and ignores wrong types", () => {
    const d = mergeData({ settings: { lookupHighlights: false, personalPath: 5 }, order: ["a"], packs: { a: { enabled: false } } });
    expect(d.settings.lookupHighlights).toBe(false);
    expect(d.settings.personalPath).toBe("Personal dictionary.md");
    expect(d.order).toEqual(["a"]);
    expect(d.packs.a.enabled).toBe(false);
  });
});

describe("reconcilePacks", () => {
  it("enables and appends a newly seen pack", () => {
    const d = reconcilePacks(mergeData({ order: ["a"], packs: { a: { enabled: true } } }), ["a", "b"]);
    expect(d.packs.b).toEqual({ enabled: true });
    expect(d.order).toEqual(["a", "b"]);
  });

  it("keeps a disabled pack disabled and keeps the user's order", () => {
    const d = reconcilePacks(mergeData({ order: ["b", "a"], packs: { a: { enabled: false }, b: { enabled: true } } }), ["a", "b"]);
    expect(d.packs.a.enabled).toBe(false);
    expect(d.order).toEqual(["b", "a"]);
  });

  it("keeps prefs for a pack that is briefly missing (sync in progress)", () => {
    const d = reconcilePacks(mergeData({ order: ["a", "b"], packs: { a: { enabled: false }, b: { enabled: true } } }), ["b"]);
    expect(d.packs.a).toEqual({ enabled: false });
    expect(d.order).toEqual(["a", "b"]);
  });
});
