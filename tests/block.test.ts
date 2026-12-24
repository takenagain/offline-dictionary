import { afterEach, describe, expect, it, vi } from "vitest";
import { gzipSync } from "fflate";
import { Block } from "../src/pack/block";
import { entry } from "./helpers/pack-fixture";

const pack = (text: string) => gzipSync(new TextEncoder().encode(text));
const records = Array.from({ length: 500 }, (_, i) => ({ k: `w${String(i).padStart(3, "0")}`, e: [entry("w", `number ${i}`)] }));

afterEach(() => void vi.restoreAllMocks());

describe("Block", () => {
  it("gives a record by its key, and nothing for a key it lacks", () => {
    const block = Block.unpack(pack(JSON.stringify(records)));
    expect(block.find("w000")).toEqual(records[0]);
    expect(block.find("w250")).toEqual(records[250]);
    expect(block.find("w499")).toEqual(records[499]);
    for (const absent of ["a", "w2505", "z"]) expect(block.find(absent)).toBeUndefined();
  });

  it("parses a few records for one word, not the whole block", () => {
    const text = JSON.stringify(records);
    const parse = vi.spyOn(JSON, "parse");
    Block.unpack(pack(text)).find("w123");
    const parsed = parse.mock.calls.reduce((sum, [part]) => sum + part.length, 0);
    expect(parsed).toBeGreaterThan(0);
    expect(parsed).toBeLessThan(text.length / 20);
  });

  it("gives the records that start with a prefix, in order", () => {
    const block = Block.unpack(pack(JSON.stringify(records)));
    expect(block.startingWith("w12").map((r) => r.k)).toEqual(Array.from({ length: 10 }, (_, i) => `w12${i}`));
    expect(block.startingWith("")).toEqual(records);
    expect(block.startingWith("x")).toEqual([]);
  });

  it("is not misled by letters outside ASCII or by text that looks like a record", () => {
    const odd = [
      { k: 'a "quoted" \\ key', e: [entry("a", 'about {"k":"b"} and \\"')] },
      { k: "café", e: [entry("café", "ˈkæfeɪ 😀")] },
      { k: "été", f: ["café"] },
      { k: "日本", e: [entry("日本", "国")] },
    ];
    const block = Block.unpack(pack(JSON.stringify(odd)));
    for (const record of odd) expect(block.find(record.k)).toEqual(record);
    expect(block.startingWith("")).toEqual(odd);
  });

  it("reads a pack of another builder, with spaces or another order of the fields", () => {
    const other = records.slice(0, 20).map(({ k, e }) => ({ e, k }));
    for (const text of [JSON.stringify(other), JSON.stringify(records.slice(0, 20), null, 2)]) {
      const block = Block.unpack(pack(text));
      expect(block.find("w007")).toEqual(records[7]);
      expect(block.startingWith("w01")).toHaveLength(10);
    }
  });

  it("refuses what is not a list of records", () => {
    for (const text of ["not json", "{}", "[1]", '[{"e":[]}]']) expect(() => Block.unpack(pack(text))).toThrow();
    expect(Block.unpack(pack("[]")).find("a")).toBeUndefined();
  });
});
