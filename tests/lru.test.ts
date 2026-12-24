import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LruCache } from "../src/pack/lru";

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

describe("LruCache", () => {
  it("forgets everything when nobody has used it for a while", () => {
    const cache = new LruCache<string, number>(8, 30_000);
    cache.set("a", 1);
    vi.advanceTimersByTime(20_000);
    expect(cache.get("a")).toBe(1);
    vi.advanceTimersByTime(20_000);
    expect(cache.size).toBe(1);
    vi.advanceTimersByTime(10_000);
    expect(cache.size).toBe(0);
  });

  it("leaves no timer behind when it is cleared or empty", () => {
    const cache = new LruCache<string, number>(8, 30_000);
    expect(cache.get("a")).toBeUndefined();
    expect(vi.getTimerCount()).toBe(0);
    cache.set("a", 1);
    cache.clear();
    expect(cache.size).toBe(0);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("keeps its values without a limit in time when none is given", () => {
    const cache = new LruCache<string, number>(8);
    cache.set("a", 1);
    expect(vi.getTimerCount()).toBe(0);
  });
});
