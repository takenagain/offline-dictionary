// Small least-recently-used cache. Keeps decoded blocks bounded on iPad-sized memory.
export class LruCache<K, V> {
  private readonly items = new Map<K, V>();

  constructor(private readonly capacity: number) {}

  get(key: K): V | undefined {
    const value = this.items.get(key);
    if (value === undefined) return undefined;
    this.items.delete(key);
    this.items.set(key, value);
    return value;
  }

  set(key: K, value: V): void {
    this.items.delete(key);
    this.items.set(key, value);
    while (this.items.size > this.capacity) {
      const oldest = this.items.keys().next().value as K;
      this.items.delete(oldest);
    }
  }

  delete(key: K): void {
    this.items.delete(key);
  }

  deleteMatching(predicate: (key: K) => boolean): void {
    for (const key of [...this.items.keys()]) if (predicate(key)) this.items.delete(key);
  }

  get size(): number {
    return this.items.size;
  }
}
