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
  const r: Record<string, any> = typeof raw === "object" && raw !== null ? (raw as Record<string, any>) : {};
  const s: Record<string, any> = typeof r.settings === "object" && r.settings !== null ? r.settings : {};
  const packs: Record<string, { enabled: boolean }> = {};
  if (typeof r.packs === "object" && r.packs !== null) {
    for (const [id, v] of Object.entries(r.packs as Record<string, any>)) {
      packs[id] = { enabled: typeof v?.enabled === "boolean" ? v.enabled : true };
    }
  }
  return {
    settings: {
      lookupHighlights: typeof s.lookupHighlights === "boolean" ? s.lookupHighlights : true,
      personalPath: typeof s.personalPath === "string" && s.personalPath.trim() !== "" ? s.personalPath.trim() : DEFAULT_PERSONAL_PATH,
      catalogueUrl: typeof s.catalogueUrl === "string" && s.catalogueUrl.trim() !== "" ? s.catalogueUrl.trim() : DEFAULT_CATALOGUE_URL,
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

// Installed packs in the user's order, enabled ones only.
export function enabledInOrder(data: PluginData, installedIds: string[]): string[] {
  const installed = new Set(installedIds);
  const ordered = data.order.filter((id) => installed.has(id));
  for (const id of installedIds) if (!ordered.includes(id)) ordered.push(id);
  return ordered.filter((id) => data.packs[id]?.enabled !== false);
}
