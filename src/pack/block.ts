import { gunzipSync } from "fflate";
import { decodeBlockJson, type PackRecord } from "./format";

// A record begins with these bytes: {"k":"
// Inside a JSON text the quotes would have backslashes, so the bytes cannot occur anywhere else.
const RECORD = [0x7b, 0x22, 0x6b, 0x22, 0x3a, 0x22];
const text = new TextDecoder();

// One block of a pack, unpacked but not parsed: about 4,000 records, sorted by key. A lookup wants one of them.
// As objects they would take three times the memory, and making them is most of the work of a lookup.
export class Block {
  private constructor(
    private readonly bytes: Uint8Array,
    // Where each record begins.
    private readonly starts: Uint32Array,
  ) {}

  static unpack(gz: Uint8Array): Block {
    let bytes = gunzipSync(gz);
    // Another builder may use spaces or another order of the fields. Such a block is written again in the usual form.
    if (!startsRecord(bytes, 1)) {
      const records = decodeBlockJson(text.decode(bytes)).map((record) => Object.assign({ k: record.k }, record));
      bytes = new TextEncoder().encode(JSON.stringify(records));
    }
    const starts: number[] = [];
    for (let i = bytes.indexOf(RECORD[0]); i >= 0; i = bytes.indexOf(RECORD[0], i + 1)) {
      if (startsRecord(bytes, i)) starts.push(i);
    }
    return new Block(bytes, Uint32Array.from(starts));
  }

  find(key: string): PackRecord | undefined {
    const i = this.first((k) => k >= key);
    const record = i < this.starts.length ? this.records(i, i + 1)[0] : undefined;
    return record?.k === key ? record : undefined;
  }

  // Keys with one prefix stand next to each other.
  startingWith(prefix: string): PackRecord[] {
    return this.records(
      this.first((k) => k >= prefix),
      this.first((k) => k >= prefix && !k.startsWith(prefix)),
    );
  }

  private records(from: number, to: number): PackRecord[] {
    if (from >= to) return [];
    // The byte before the next record is a comma, the last byte of the block is the closing bracket.
    const end = (this.starts[to] ?? this.bytes.length) - 1;
    return decodeBlockJson(`[${text.decode(this.bytes.subarray(this.starts[from], end))}]`);
  }

  // The first record whose key passes the test, or the number of records. All keys after it must pass too.
  private first(passes: (key: string) => boolean): number {
    let lo = 0;
    let hi = this.starts.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (passes(this.records(mid, mid + 1)[0].k)) hi = mid;
      else lo = mid + 1;
    }
    return lo;
  }
}

function startsRecord(bytes: Uint8Array, at: number): boolean {
  return RECORD.every((byte, i) => bytes[at + i] === byte);
}
