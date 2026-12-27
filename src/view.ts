import { ItemView, setIcon, type WorkspaceLeaf } from "obsidian";
import type OfflineDictionaryPlugin from "./main";
import { INCOMPLETE_MESSAGE, lookupAll, nothingFoundHints, type DictionaryResult } from "./lookup/lookup";
import { suggest } from "./lookup/suggest";
import { visibleEntries, type SortMode } from "./personal/list";
import type { NoteEntry } from "./personal/note";
import type { Origin } from "./personal/service";
import { headwordFor } from "./personal/summary";
import type { Entry } from "./pack/format";
import type { Pack } from "./pack/pack";
import { creditLinks, NoWebAssemblyError, type PhraseCredit, type PhraseHit } from "./phrases/pack";
import type { PhraseStore } from "./phrases/store";

export const VIEW_TYPE = "offline-dictionary-view";
const SENSE_PREVIEW = 5;
const SUGGEST_DELAY_MS = 120;
const HISTORY_LIMIT = 100;
const EXAMPLES_PER_PAGE = 10;

type Tab = "lookup" | "saved";

// Example sentences of one source.
type Examples =
  | { status: "searching" }
  | { status: "message"; text: string }
  | { status: "found"; total: number; hits: PhraseHit[]; credit: PhraseCredit };

interface Current {
  query: string;
  origin: Origin | null;
  results: DictionaryResult[];
  // Of each installed source. Empty when the query is a single word.
  examples: Map<PhraseStore, Examples>;
}

interface HistoryItem {
  query: string;
  origin: Origin | null;
}

export class DictionaryView extends ItemView {
  private searchInput!: HTMLInputElement;
  private suggestList!: HTMLUListElement;
  private suggestions: string[] = [];
  private activeSuggestion = -1;
  private suggestTimer = 0;
  private suggestToken = 0;
  private lookupToken = 0;
  private hintToken = 0;
  private blurTimer = 0;

  private history: HistoryItem[] = [];
  private historyIndex = -1;
  private current: Current | null = null;
  private expanded = new Set<string>();
  private lastHighlightKey: string | null = null;

  private tabButtons!: Record<Tab, HTMLButtonElement>;
  private panels!: Record<Tab, HTMLElement>;
  private headwordEl!: HTMLElement;
  private pronunciationEl!: HTMLElement;
  private backButton!: HTMLButtonElement;
  private forwardButton!: HTMLButtonElement;
  private saveButton!: HTMLButtonElement;
  private bodyEl!: HTMLElement;
  private savedFilter!: HTMLInputElement;
  private savedSort!: HTMLSelectElement;
  private savedList!: HTMLUListElement;
  private savedEntries: NoteEntry[] = [];

  constructor(
    leaf: WorkspaceLeaf,
    private readonly plugin: OfflineDictionaryPlugin,
  ) {
    super(leaf);
  }

  getViewType(): string {
    return VIEW_TYPE;
  }

  getDisplayText(): string {
    return "Dictionary";
  }

  getIcon(): string {
    return "book-open";
  }

  async onOpen(): Promise<void> {
    this.contentEl.empty();
    this.contentEl.addClass("od-view");
    this.buildDom();
    await this.plugin.rescan();
    this.renderAll();
    await this.refreshSaved();
  }

  containsNode(node: Node | null): boolean {
    return node !== null && this.containerEl.contains(node);
  }

  // Highlight lookups come from the plugin's selection watcher. The same highlight is not looked up twice.
  lookupHighlight(text: string, origin: Origin | null): void {
    const key = `${text}\u0000${origin?.sourcePath ?? ""}\u0000${origin?.sentence ?? ""}`;
    if (key === this.lastHighlightKey) return;
    void this.lookup(text, origin, "new");
    // lookup() clears the key synchronously, so set it after starting the lookup.
    this.lastHighlightKey = key;
  }

  // Settings or the enabled set changed: look the current word up again.
  refresh(): void {
    if (this.current) void this.lookup(this.current.query, this.current.origin, "refresh");
    else this.renderAll();
    void this.refreshSaved();
  }

  // The personal note changed (sync, hand edit or this plugin).
  onPersonalChanged(): void {
    this.updateSaveButton();
    void this.refreshSaved();
  }

  async lookup(query: string, origin: Origin | null, mode: "new" | "history" | "refresh"): Promise<void> {
    const q = query.trim().replace(/\s+/g, " ");
    if (q === "") return;
    this.lastHighlightKey = null;
    const token = ++this.lookupToken;
    this.hideSuggestions();
    this.searchInput.value = q;
    if (mode === "new") this.setTab("lookup");
    let results: DictionaryResult[];
    try {
      if (mode === "new") await this.plugin.rescanIfStale();
      const packs = this.plugin.enabledPacks();
      results = packs.length > 0 ? await lookupAll(packs, q) : [];
    } catch (err) {
      if (token === this.lookupToken) this.showError(err);
      return;
    }
    if (token !== this.lookupToken) return;
    if (mode === "new") this.pushHistory({ query: q, origin });
    const sources = q.includes(" ") ? this.plugin.phrases.filter((store) => store.status !== "absent") : [];
    this.current = { query: q, origin, results, examples: new Map(sources.map((store) => [store, { status: "searching" }])) };
    this.expanded.clear();
    for (const store of sources) void this.loadExamples(this.current, store);
    this.renderAll();
    if (mode !== "refresh") this.bodyEl.scrollTop = 0;
  }

  // The dictionary entries are on screen already. Whatever happens here changes the section of this source only.
  private async loadExamples(current: Current, store: PhraseStore): Promise<void> {
    const shown = current.examples.get(store);
    const before = shown?.status === "found" ? shown.hits : [];
    let examples: Examples;
    try {
      const answer = await store.search(current.query, EXAMPLES_PER_PAGE, before.length);
      examples =
        "error" in answer
          ? { status: "message", text: answer.error }
          : { status: "found", ...answer, hits: [...before, ...answer.hits] };
    } catch (err) {
      const text =
        err instanceof NoWebAssemblyError
          ? "Example sentences need WebAssembly, which is off on this device. Lockdown Mode turns it off. Dictionaries still work."
          : INCOMPLETE_MESSAGE;
      examples = { status: "message", text };
    }
    current.examples.set(store, examples);
    if (this.current !== current) return;
    const top = this.bodyEl.scrollTop;
    this.renderBody();
    this.bodyEl.scrollTop = top;
  }

  private buildDom(): void {
    const root = this.contentEl.createDiv({ cls: "od-root" });

    const search = root.createDiv({ cls: "od-search" });
    this.searchInput = search.createEl("input", {
      type: "search",
      cls: "od-search-input",
      attr: {
        placeholder: "Search dictionaries",
        "aria-label": "Search dictionaries",
        role: "combobox",
        "aria-autocomplete": "list",
        "aria-expanded": "false",
        "aria-controls": "od-suggestions",
        autocomplete: "off",
        autocapitalize: "off",
        spellcheck: "false",
      },
    });
    this.suggestList = search.createEl("ul", {
      cls: "od-suggestions",
      attr: { id: "od-suggestions", role: "listbox", "aria-label": "Suggestions", hidden: "" },
    });
    this.searchInput.addEventListener("input", () => this.onSearchInput());
    this.searchInput.addEventListener("keydown", (e) => this.onSearchKey(e));
    this.searchInput.addEventListener("blur", () => {
      this.blurTimer = window.setTimeout(() => this.hideSuggestions(), 150);
    });

    const tabs = root.createDiv({ cls: "od-tabs", attr: { role: "tablist" } });
    this.tabButtons = {
      lookup: tabs.createEl("button", { cls: "od-tab", text: "Look up", attr: { type: "button", role: "tab", id: "od-tab-lookup", "aria-controls": "od-panel-lookup" } }),
      saved: tabs.createEl("button", { cls: "od-tab", text: "Saved", attr: { type: "button", role: "tab", id: "od-tab-saved", "aria-controls": "od-panel-saved" } }),
    };
    this.tabButtons.lookup.addEventListener("click", () => this.setTab("lookup"));
    this.tabButtons.saved.addEventListener("click", () => this.setTab("saved"));

    const lookupPanel = root.createDiv({ cls: "od-panel", attr: { role: "tabpanel", id: "od-panel-lookup", "aria-labelledby": "od-tab-lookup" } });
    const header = lookupPanel.createDiv({ cls: "od-header" });
    const nav = header.createDiv({ cls: "od-nav" });
    this.backButton = this.iconButton(nav, "arrow-left", "Back", () => this.step(-1));
    this.forwardButton = this.iconButton(nav, "arrow-right", "Forward", () => this.step(1));
    const titleRow = header.createDiv({ cls: "od-title-row" });
    this.headwordEl = titleRow.createEl("h2", { cls: "od-headword" });
    this.pronunciationEl = titleRow.createSpan({ cls: "od-pronunciation" });
    this.saveButton = this.iconButton(header, "star", "Save word", () => void this.toggleSave());
    this.saveButton.addClass("od-save");
    this.bodyEl = lookupPanel.createDiv({ cls: "od-body", attr: { "aria-live": "polite" } });

    const savedPanel = root.createDiv({ cls: "od-panel", attr: { role: "tabpanel", id: "od-panel-saved", "aria-labelledby": "od-tab-saved", hidden: "" } });
    const controls = savedPanel.createDiv({ cls: "od-saved-controls" });
    this.savedFilter = controls.createEl("input", {
      type: "search",
      cls: "od-saved-filter",
      attr: { placeholder: "Filter saved words", "aria-label": "Filter saved words" },
    });
    this.savedSort = controls.createEl("select", { cls: "od-saved-sort", attr: { "aria-label": "Sort saved words" } });
    this.savedSort.createEl("option", { value: "newest", text: "Newest first" });
    this.savedSort.createEl("option", { value: "az", text: "A to Z" });
    this.savedFilter.addEventListener("input", () => this.renderSaved());
    this.savedSort.addEventListener("change", () => this.renderSaved());
    this.savedList = savedPanel.createEl("ul", { cls: "od-saved-list", attr: { "aria-label": "Saved words" } });

    this.panels = { lookup: lookupPanel, saved: savedPanel };
    this.setTab("lookup");
  }

  private iconButton(parent: HTMLElement, icon: string, label: string, onClick: () => void): HTMLButtonElement {
    const btn = parent.createEl("button", { cls: "od-icon-button", attr: { type: "button", "aria-label": label, title: label } });
    setIcon(btn, icon);
    btn.addEventListener("click", onClick);
    return btn;
  }

  private setTab(tab: Tab): void {
    for (const name of ["lookup", "saved"] as Tab[]) {
      const selected = name === tab;
      this.tabButtons[name].setAttribute("aria-selected", String(selected));
      this.tabButtons[name].toggleClass("is-active", selected);
      this.panels[name].hidden = !selected;
    }
    if (tab === "saved") void this.refreshSaved();
  }

  private renderAll(): void {
    this.renderHeader();
    this.renderBody();
    this.updateNav();
  }

  private renderHeader(): void {
    if (!this.current) {
      this.headwordEl.setText("Dictionary");
      this.pronunciationEl.setText("");
      this.saveButton.hidden = true;
      return;
    }
    const { query, results } = this.current;
    this.headwordEl.setText(headwordFor(query, results));
    const pronunciation = results.flatMap((r) => r.entries).find((e) => e.i)?.i ?? "";
    this.pronunciationEl.setText(pronunciation);
    this.saveButton.hidden = false;
    this.updateSaveButton();
  }

  private renderBody(): void {
    const body = this.bodyEl;
    body.empty();
    const installed = this.plugin.installedIds().length;
    const enabled = this.plugin.enabledPacks();

    if (installed === 0) {
      body.createDiv({ cls: "od-empty", text: "No dictionaries installed yet. Install one in the settings to start looking up words." });
      this.settingsButton(body, "Open dictionary settings");
      this.renderExamples(body);
      return;
    }
    if (enabled.length === 0) {
      body.createDiv({ cls: "od-empty", text: "All dictionaries are turned off. Turn one on in the settings." });
      this.settingsButton(body, "Open dictionary settings");
      this.renderExamples(body);
      return;
    }
    if (!this.current) {
      body.createDiv({ cls: "od-empty", text: "Highlight a word in a note, or search above." });
      return;
    }

    const { query, results } = this.current;
    if (!results.some((r) => r.status === "found")) this.renderNotFound(body, query, results, enabled);
    const missing = results.filter((r) => r.status === "missing");
    for (const result of results) if (result.status !== "missing") this.renderSection(body, result, query);
    if (missing.length > 0 && missing.length < results.length) {
      body.createDiv({ cls: "od-muted", text: `No entry in: ${missing.map((r) => r.dictionaryName).join(", ")}.` });
    }
    this.renderExamples(body);
  }

  private renderExamples(body: HTMLElement): void {
    const current = this.current;
    if (current) for (const [store, examples] of current.examples) this.renderExamplesOf(body, current, store, examples);
  }

  private renderExamplesOf(body: HTMLElement, current: Current, store: PhraseStore, examples: Examples): void {
    const section = body.createEl("details", { cls: "od-section od-examples" });
    section.open = true;
    section.createEl("summary", { cls: "od-section-title", text: `Examples from ${store.source.name}` });
    const content = section.createDiv({ cls: "od-section-body" });
    if (examples.status === "searching") {
      content.createDiv({ cls: "od-muted", text: "Searching…" });
      return;
    }
    if (examples.status === "message") {
      content.createDiv({ cls: "od-message", text: examples.text });
      return;
    }
    const { total, hits, credit } = examples;
    if (total === 0) {
      content.createDiv({ cls: "od-muted", text: `No sentence has "${current.query}". A * stands for any one word.` });
    } else {
      content.createDiv({ cls: "od-muted", text: total === 1 ? "1 sentence" : `${total.toLocaleString()} sentences` });
      const list = content.createEl("ul", { cls: "od-hits" });
      for (const hit of hits) this.renderHit(list, hit);
    }
    if (hits.length < total) {
      const more = content.createEl("button", { cls: "od-show-all", text: "Show more sentences", attr: { type: "button" } });
      more.addEventListener("click", () => {
        more.disabled = true;
        void this.loadExamples(current, store);
      });
    }
    const line = section.createDiv({ cls: "od-attribution", text: `${credit.attribution} ` });
    line.createEl("a", { text: credit.license, href: credit.licenseUrl });
  }

  private renderHit(list: HTMLElement, hit: PhraseHit): void {
    const li = list.createEl("li");
    const [start, end] = hit.range;
    li.appendText(hit.text.slice(0, start));
    li.createEl("mark", { text: hit.text.slice(start, end) });
    li.appendText(hit.text.slice(end));
    for (const { text, href, label } of creditLinks(hit)) {
      li.createEl("a", { cls: "od-source", text, href, attr: label === undefined ? {} : { "aria-label": label } });
    }
  }

  private settingsButton(parent: HTMLElement, label: string): void {
    const btn = parent.createEl("button", { cls: "od-button", text: label, attr: { type: "button" } });
    btn.addEventListener("click", () => this.plugin.openSettings());
  }

  private renderNotFound(body: HTMLElement, query: string, results: DictionaryResult[], packs: Pack[]): void {
    body.createDiv({ cls: "od-empty", text: `No entry for "${query}" in the enabled dictionaries.` });
    const hints = nothingFoundHints(query, results);
    if (!hints) return;
    if (hints.kind === "words") {
      const row = body.createDiv({ cls: "od-hint" });
      row.createSpan({ cls: "od-muted", text: "Look up each word:" });
      for (const w of hints.words) this.chip(row, w);
      return;
    }
    const row = body.createDiv({ cls: "od-hint" });
    row.createSpan({ cls: "od-muted", text: "Nearby entries:" });
    const token = ++this.hintToken;
    void suggest(packs, hints.prefix, () => token !== this.hintToken).then((list) => {
      if (token !== this.hintToken) return;
      if (list.length === 0) row.createSpan({ cls: "od-muted", text: " none" });
      for (const w of list) this.chip(row, w);
    });
  }

  private renderSection(body: HTMLElement, result: DictionaryResult, query: string): void {
    const section = body.createEl("details", { cls: "od-section" });
    section.open = true;
    section.createEl("summary", { cls: "od-section-title", text: result.dictionaryName });
    const content = section.createDiv({ cls: "od-section-body" });

    if (result.status === "incomplete") {
      content.createDiv({ cls: "od-message", text: result.message ?? "Still syncing or incomplete." });
      return;
    }
    if (result.entries.length > 0) this.renderEntries(content, result.entries, `${result.dictionaryId}|${result.key ?? query}`);
    for (const form of result.forms) {
      content.createDiv({ cls: "od-form", text: `${result.key ?? query}: see ${form.lemma}` });
      if (form.entries.length === 0) content.createDiv({ cls: "od-muted", text: `No entry for ${form.lemma} here.` });
      else this.renderEntries(content, form.entries, `${result.dictionaryId}|${form.lemma}`);
    }
    const credit = [result.attribution, result.license].filter((x): x is string => !!x).join(" · ");
    if (credit) section.createDiv({ cls: "od-attribution", text: credit });
  }

  private renderEntries(parent: HTMLElement, entries: Entry[], groupKey: string): void {
    // Entries without a part of speech come first and get no heading.
    const groups = new Map<string, Array<{ entry: Entry; index: number }>>([["", []]]);
    entries.forEach((entry, index) => {
      const pos = (entry.p ?? "").trim();
      const list = groups.get(pos) ?? [];
      list.push({ entry, index });
      groups.set(pos, list);
    });
    for (const [pos, list] of groups) {
      if (pos) parent.createEl("h4", { cls: "od-pos", text: pos });
      for (const { entry, index } of list) this.renderEntry(parent, entry, `${groupKey}#${index}`);
    }
  }

  private renderEntry(parent: HTMLElement, entry: Entry, key: string): void {
    const wrap = parent.createDiv({ cls: "od-entry" });
    const senses = entry.s ?? [];
    const showAll = this.expanded.has(key) || senses.length <= SENSE_PREVIEW;
    const ol = wrap.createEl("ol", { cls: "od-senses" });
    for (const sense of showAll ? senses : senses.slice(0, SENSE_PREVIEW)) {
      const li = ol.createEl("li", { cls: "od-sense" });
      if (sense.t && sense.t.length > 0) li.createSpan({ cls: "od-labels", text: `(${sense.t.join(", ")}) ` });
      li.createSpan({ text: sense.d });
      for (const example of sense.x ?? []) li.createDiv({ cls: "od-example", text: example });
      this.relations(li, sense.y, sense.a);
    }
    if (!showAll) {
      const btn = wrap.createEl("button", {
        cls: "od-show-all",
        text: `Show all ${senses.length} senses`,
        attr: { type: "button", "aria-expanded": "false" },
      });
      btn.addEventListener("click", () => {
        const top = this.bodyEl.scrollTop;
        this.expanded.add(key);
        this.renderBody();
        this.bodyEl.scrollTop = top;
      });
    }
    this.relations(wrap, entry.y, entry.a);
  }

  private relations(parent: HTMLElement, synonyms?: string[], antonyms?: string[]): void {
    const rows: Array<[string, string[] | undefined]> = [
      ["Synonyms", synonyms],
      ["Antonyms", antonyms],
    ];
    for (const [label, words] of rows) {
      if (!words || words.length === 0) continue;
      const row = parent.createDiv({ cls: "od-relations" });
      row.createSpan({ cls: "od-muted", text: `${label}: ` });
      for (const w of words) this.chip(row, w);
    }
  }

  private chip(parent: HTMLElement, word: string): void {
    const btn = parent.createEl("button", {
      cls: "od-chip",
      text: word,
      attr: { type: "button", "aria-label": `Look up ${word}` },
    });
    btn.addEventListener("click", () => void this.lookup(word, null, "new"));
  }

  private showError(err: unknown): void {
    this.bodyEl.empty();
    const message = err instanceof Error ? err.message : String(err);
    this.bodyEl.createDiv({ cls: "od-message", text: `Lookup failed: ${message}` });
  }

  private pushHistory(item: HistoryItem): void {
    const last = this.history[this.historyIndex];
    if (last && last.query === item.query) {
      this.history[this.historyIndex] = item;
      return;
    }
    this.history = this.history.slice(0, this.historyIndex + 1);
    this.history.push(item);
    if (this.history.length > HISTORY_LIMIT) this.history.shift();
    this.historyIndex = this.history.length - 1;
  }

  private step(delta: number): void {
    const next = this.historyIndex + delta;
    if (next < 0 || next >= this.history.length) return;
    this.historyIndex = next;
    const item = this.history[next];
    void this.lookup(item.query, item.origin, "history");
    this.updateNav();
  }

  private updateNav(): void {
    this.backButton.disabled = this.historyIndex <= 0;
    this.forwardButton.disabled = this.historyIndex >= this.history.length - 1;
  }

  private updateSaveButton(): void {
    if (!this.current) return;
    const heading = headwordFor(this.current.query, this.current.results);
    const saved = this.plugin.isSaved(heading);
    this.saveButton.setAttribute("aria-pressed", String(saved));
    this.saveButton.setAttribute("aria-label", saved ? "Remove from saved words" : "Save word");
    this.saveButton.setAttribute("title", saved ? "Remove from saved words" : "Save word");
    this.saveButton.toggleClass("is-active", saved);
    setIcon(this.saveButton, saved ? "star-off" : "star");
  }

  private async toggleSave(): Promise<void> {
    if (!this.current) return;
    const { query, results, origin } = this.current;
    const heading = headwordFor(query, results);
    if (this.plugin.isSaved(heading)) {
      await this.plugin.personal.remove(heading);
    } else {
      await this.plugin.personal.save(query, results, origin);
    }
    await this.plugin.refreshSavedIds();
    this.updateSaveButton();
    await this.refreshSaved();
  }

  private async refreshSaved(): Promise<void> {
    this.savedEntries = await this.plugin.personal.entries();
    this.renderSaved();
  }

  private renderSaved(): void {
    const list = this.savedList;
    list.empty();
    if (this.savedEntries.length === 0) {
      list.createEl("li", { cls: "od-empty", text: "No saved words yet. Highlight a word, then tap the star." });
      return;
    }
    const rows = visibleEntries(this.savedEntries, this.savedFilter.value, this.savedSort.value as SortMode);
    if (rows.length === 0) {
      list.createEl("li", { cls: "od-empty", text: "No saved word matches the filter." });
      return;
    }
    for (const entry of rows) {
      const li = list.createEl("li", { cls: "od-saved-item" });
      const open = li.createEl("button", {
        cls: "od-saved-row",
        attr: { type: "button", "aria-label": `Look up ${entry.heading}` },
      });
      open.createSpan({ cls: "od-saved-word", text: entry.heading });
      const first = entry.definitions[0];
      if (first) open.createSpan({ cls: "od-muted od-saved-def", text: first.text });
      open.addEventListener("click", () => {
        void this.lookup(entry.heading, null, "new");
      });
      const remove = this.iconButton(li, "trash-2", `Remove ${entry.heading}`, () => {
        void this.plugin.personal.remove(entry.heading).then(() => this.plugin.refreshSavedIds());
      });
      remove.addClass("od-saved-remove");
    }
  }

  private onSearchInput(): void {
    window.clearTimeout(this.suggestTimer);
    this.suggestTimer = window.setTimeout(() => void this.updateSuggestions(), SUGGEST_DELAY_MS);
  }

  private async updateSuggestions(): Promise<void> {
    const q = this.searchInput.value;
    const token = ++this.suggestToken;
    if (q.trim() === "") {
      this.hideSuggestions();
      return;
    }
    let list: string[];
    try {
      list = await suggest(this.plugin.enabledPacks(), q, () => token !== this.suggestToken);
    } catch {
      list = [];
    }
    if (token !== this.suggestToken) return;
    this.suggestions = list;
    this.activeSuggestion = -1;
    this.renderSuggestions();
  }

  private renderSuggestions(): void {
    this.suggestList.empty();
    if (this.suggestions.length === 0) {
      this.hideSuggestions();
      return;
    }
    this.suggestList.hidden = false;
    this.searchInput.setAttribute("aria-expanded", "true");
    this.suggestions.forEach((word, i) => {
      const li = this.suggestList.createEl("li", {
        cls: "od-suggestion",
        text: word,
        attr: { role: "option", id: `od-sug-${i}`, "aria-selected": String(i === this.activeSuggestion) },
      });
      li.toggleClass("is-active", i === this.activeSuggestion);
      li.addEventListener("mousedown", (e) => e.preventDefault());
      li.addEventListener("click", () => void this.lookup(word, null, "new"));
    });
  }

  // Also drops a suggestion search that is still waiting or running, so the list cannot reopen over the result.
  private hideSuggestions(): void {
    window.clearTimeout(this.suggestTimer);
    this.suggestToken++;
    window.clearTimeout(this.blurTimer);
    this.suggestions = [];
    this.activeSuggestion = -1;
    this.suggestList.empty();
    this.suggestList.hidden = true;
    this.searchInput.setAttribute("aria-expanded", "false");
    this.searchInput.removeAttribute("aria-activedescendant");
  }

  private onSearchKey(e: KeyboardEvent): void {
    const open = this.suggestions.length > 0;
    if (e.key === "ArrowDown" && open) {
      e.preventDefault();
      this.moveActive(1);
    } else if (e.key === "ArrowUp" && open) {
      e.preventDefault();
      this.moveActive(-1);
    } else if (e.key === "Enter") {
      e.preventDefault();
      const picked = open && this.activeSuggestion >= 0 ? this.suggestions[this.activeSuggestion] : this.searchInput.value;
      void this.lookup(picked, null, "new");
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      this.hideSuggestions();
    }
  }

  private moveActive(delta: number): void {
    const n = this.suggestions.length;
    this.activeSuggestion = (this.activeSuggestion + delta + n) % n;
    this.renderSuggestions();
    this.searchInput.setAttribute("aria-activedescendant", `od-sug-${this.activeSuggestion}`);
  }
}
