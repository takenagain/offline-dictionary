import { describe, expect, it } from "vitest";
import { zipSync } from "fflate";
import { buildPack } from "./helpers/pack-fixture";
import { parseCatalogue, isAllowedUrl, compareVersions, groupByLanguage, CatalogueError } from "../src/install/catalogue";
import { checkPackZip, sha256Hex, PackZipError } from "../src/install/zip";

const hex64 = "a".repeat(64);

function catalogueEntry(id: string, language: string, extra: Record<string, unknown> = {}) {
  return {
    id,
    name: `Dict ${id}`,
    language,
    languageName: language === "en" ? "English" : "French",
    version: "2026-10-01",
    url: `https://example.invalid/${id}.zip`,
    zipBytes: 1234,
    sha256: hex64,
    ...extra,
  };
}

describe("parseCatalogue", () => {
  it("accepts a catalogue in format 1", () => {
    const c = parseCatalogue({ format: 1, packs: [catalogueEntry("wiktionary-en", "en")] });
    expect(c.packs[0].id).toBe("wiktionary-en");
  });

  it("rejects another format number", () => {
    expect(() => parseCatalogue({ format: 2, packs: [] })).toThrow(CatalogueError);
  });

  it("rejects a pack id that could escape the dictionaries folder", () => {
    expect(() => parseCatalogue({ format: 1, packs: [catalogueEntry("../x", "en")] })).toThrow(/id/);
  });

  it("rejects a checksum that is not 64 hex characters", () => {
    expect(() => parseCatalogue({ format: 1, packs: [catalogueEntry("a", "en", { sha256: "xyz" })] })).toThrow(/sha256/);
  });

  it("rejects a non-https download url", () => {
    expect(() => parseCatalogue({ format: 1, packs: [catalogueEntry("a", "en", { url: "file:///etc/passwd" })] })).toThrow(/url/);
  });

  it("accepts plain http only from this computer", () => {
    expect(isAllowedUrl("https://example.com/catalog.json")).toBe(true);
    expect(isAllowedUrl("http://localhost:8000/catalog.json")).toBe(true);
    expect(isAllowedUrl("http://example.com/catalog.json")).toBe(false);
  });

  it("accepts http for a local test server", () => {
    const c = parseCatalogue({ format: 1, packs: [catalogueEntry("a", "en", { url: "http://127.0.0.1:8000/a.zip" })] });
    expect(c.packs).toHaveLength(1);
  });
});

describe("groupByLanguage", () => {
  it("groups packs by language name, languages sorted by name", () => {
    const c = parseCatalogue({
      format: 1,
      packs: [catalogueEntry("fr-1", "fr"), catalogueEntry("en-1", "en"), catalogueEntry("en-2", "en")],
    });
    const groups = groupByLanguage(c.packs);
    expect(groups.map((g) => g.languageName)).toEqual(["English", "French"]);
    expect(groups[0].packs.map((p) => p.id)).toEqual(["en-1", "en-2"]);
  });
});

describe("compareVersions", () => {
  it("orders dated and numeric versions", () => {
    expect(compareVersions("2026-10-01", "2026-09-30")).toBeGreaterThan(0);
    expect(compareVersions("1.10.0", "1.9.0")).toBeGreaterThan(0);
    expect(compareVersions("1.0.0", "1.0.0")).toBe(0);
  });
});

describe("checkPackZip", () => {
  const built = buildPack("wiktionary-en", [{ k: "ant", e: [{ w: "ant", s: [{ d: "insect" }] }] }, { k: "bee", e: [{ w: "bee", s: [{ d: "insect" }] }] }], 1);

  function zipOf(files: Record<string, Uint8Array>): Uint8Array {
    return zipSync(files);
  }
  function enc(s: string) {
    return new TextEncoder().encode(s);
  }

  it("accepts a zip with manifest.json and the listed blocks at the root", () => {
    const bytes = zipOf({ "manifest.json": enc(JSON.stringify(built.manifest)), ...Object.fromEntries(built.files) });
    const { manifest, files } = checkPackZip(bytes);
    expect(manifest.id).toBe("wiktionary-en");
    expect([...files.keys()].sort()).toEqual(["b0000.json.gz", "b0001.json.gz", "manifest.json"]);
  });

  it("rejects a file with a path outside the pack", () => {
    const bytes = zipOf({ "manifest.json": enc(JSON.stringify(built.manifest)), "../evil.js": enc("x"), ...Object.fromEntries(built.files) });
    expect(() => checkPackZip(bytes)).toThrow(PackZipError);
  });

  it("rejects a file in a folder", () => {
    const bytes = zipOf({ "manifest.json": enc(JSON.stringify(built.manifest)), "sub/b0000.json.gz": built.files.get("b0000.json.gz")!, "b0001.json.gz": built.files.get("b0001.json.gz")! });
    expect(() => checkPackZip(bytes)).toThrow(/unexpected file/);
  });

  it("rejects an unlisted block or stray file", () => {
    const bytes = zipOf({ "manifest.json": enc(JSON.stringify(built.manifest)), ...Object.fromEntries(built.files), "readme.txt": enc("hi") });
    expect(() => checkPackZip(bytes)).toThrow(/unexpected file "readme.txt"/);
  });

  it("rejects a zip that lacks a listed block", () => {
    const bytes = zipOf({ "manifest.json": enc(JSON.stringify(built.manifest)), "b0000.json.gz": built.files.get("b0000.json.gz")! });
    expect(() => checkPackZip(bytes)).toThrow(/missing block b0001.json.gz/);
  });

  it("rejects a zip whose manifest id is not the id the catalogue promised", () => {
    const bytes = zipOf({ "manifest.json": enc(JSON.stringify(built.manifest)), ...Object.fromEntries(built.files) });
    expect(() => checkPackZip(bytes, "other-id")).toThrow(/id/);
  });

  it("rejects bytes that are not a zip", () => {
    expect(() => checkPackZip(enc("not a zip at all"))).toThrow(PackZipError);
  });
});

describe("sha256Hex", () => {
  it("hashes bytes to lowercase hex", async () => {
    expect(await sha256Hex(enc("abc"))).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  });
});

function enc(s: string) {
  return new TextEncoder().encode(s);
}
