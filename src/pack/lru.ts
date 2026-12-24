// Small least-recently-used cache. Keeps blocks bounded on iPad-sized memory.
// With idleMs it forgets everything when nobody has used it for that long.
export class LruCache<K, V> {
  private readonly items = new Map<K, V>();
  private idle: ReturnType<typeof setTimeout> | undefined;

  constructor(
    private readonly capacity: number,
    private readonly idleMs?: number,
  ) {}

  get(key: K): V | undefined {
    const value = this.items.get(key);
    if (value === undefined) return undefined;
    this.items.delete(key);
    this.items.set(key, value);
    this.used();
    return value;
  }

  set(key: K, value: V): void {
    this.items.delete(key);
    this.items.set(key, value);
    while (this.items.size > this.capacity) {
      const oldest = this.items.keys().next().value as K;
      this.items.delete(oldest);
    }
    this.used();
  }

  clear(): void {
    this.items.clear();
    clearTimeout(this.idle);
  }

  private used(): void {
    if (this.idleMs === undefined) return;
    clearTimeout(this.idle);
    this.idle = setTimeout(() => this.clear(), this.idleMs);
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
