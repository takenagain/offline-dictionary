// Plugin data.json: settings, which packs are enabled, and their order. Pure, no Obsidian import.

export const DEFAULT_CATALOGUE_URL =
  "https://github.com/takenagain/offline-dictionary/releases/download/dictionaries/catalog.json";
export const DEFAULT_PERSONAL_PATH = "Personal dictionary.md";

export interface Settings {
  lookupHighlights: boolean;
  personalPath: string;
  catalogueUrl: string;
  autoCheckUpdates: boolean;
}

export interface PluginData {
  settings: Settings;
  packs: Record<string, { enabled: boolean }>;
  order: string[];
  lastCatalogueCheck: number;
}

export function mergeData(raw: unknown): PluginData {
  const r: Record<string, unknown> = isRecord(raw) ? raw : {};
  const s: Record<string, unknown> = isRecord(r.settings) ? r.settings : {};
  const packs: Record<string, { enabled: boolean }> = {};
  if (isRecord(r.packs)) {
    for (const [id, v] of Object.entries(r.packs)) {
      packs[id] = { enabled: isRecord(v) && typeof v.enabled === "boolean" ? v.enabled : true };
    }
  }
  return {
    settings: {
      lookupHighlights: typeof s.lookupHighlights === "boolean" ? s.lookupHighlights : true,
      personalPath: nonEmptyString(s.personalPath) ?? DEFAULT_PERSONAL_PATH,
      catalogueUrl: nonEmptyString(s.catalogueUrl) ?? DEFAULT_CATALOGUE_URL,
      autoCheckUpdates: typeof s.autoCheckUpdates === "boolean" ? s.autoCheckUpdates : false,
    },
    packs,
    order: Array.isArray(r.order) ? r.order.filter((x: unknown): x is string => typeof x === "string") : [],
    lastCatalogueCheck: typeof r.lastCatalogueCheck === "number" ? r.lastCatalogueCheck : 0,
  };
}

// A pack seen for the first time is enabled and goes to the end of the order. Prefs of absent packs are kept.
export function reconcilePacks(data: PluginData, installedIds: string[]): PluginData {
  const packs = { ...data.packs };
  const order = [...data.order];
  for (const id of installedIds) {
    if (!packs[id]) {
      packs[id] = { enabled: true };
      if (!order.includes(id)) order.push(id);
    }
  }
  return { ...data, packs, order };
}

// Installed packs in the user's order (order entries first, then anything not yet ordered).
export function orderedIds(data: PluginData, installedIds: string[]): string[] {
  const installed = new Set(installedIds);
  const ordered = data.order.filter((id) => installed.has(id));
  for (const id of installedIds) if (!ordered.includes(id)) ordered.push(id);
  return ordered;
}

// Installed packs in the user's order, enabled ones only.
export function enabledInOrder(data: PluginData, installedIds: string[]): string[] {
  return orderedIds(data, installedIds).filter((id) => data.packs[id]?.enabled !== false);
}

// The order after moving one pack up (delta -1) or down (delta +1). Unchanged at the ends.
export function moveInOrder(ordered: string[], id: string, delta: number): string[] {
  const i = ordered.indexOf(id);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= ordered.length) return ordered;
  const next = [...ordered];
  [next[i], next[j]] = [next[j], next[i]];
  return next;
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function nonEmptyString(v: unknown): string | undefined {
  return typeof v === "string" && v.trim() !== "" ? v.trim() : undefined;
}
