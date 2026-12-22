import type { NoteEntry } from "./note";

export type SortMode = "newest" | "az";

// Filter (word or definition text, ignoring case) and sort the saved words for the Saved tab.
export function visibleEntries(entries: NoteEntry[], filter: string, sort: SortMode): NoteEntry[] {
  const needle = filter.trim().toLowerCase();
  const matching = needle === ""
    ? entries
    : entries.filter((e) =>
        e.heading.toLowerCase().includes(needle) ||
        e.definitions.some((d) => d.text.toLowerCase().includes(needle)),
      );
  return [...matching].sort((a, b) => {
    if (sort === "az") return a.heading.localeCompare(b.heading, "en", { sensitivity: "base" });
    const da = a.savedOn ?? "";
    const db = b.savedOn ?? "";
    if (da !== db) return da < db ? 1 : -1;
    return a.heading.localeCompare(b.heading, "en", { sensitivity: "base" });
  });
}
