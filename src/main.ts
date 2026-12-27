import { Notice, Plugin, type Editor, type Menu, type MarkdownFileInfo, type MarkdownView, type TAbstractFile, type WorkspaceLeaf } from "obsidian";
import { DictionarySettingTab } from "./settings";
import { DictionaryView, VIEW_TYPE } from "./view";
import { SelectionWatcher } from "./selection-watch";
import { PersonalDictionary, type Origin } from "./personal/service";
import { lookupAll } from "./lookup/lookup";
import { cleanSelection, sentenceAround, wordAt } from "./lookup/selection";
import { originFromDomSelection } from "./origin";
import { PackStore } from "./store";
import { PhraseStore } from "./phrases/store";
import { PHRASE_SOURCES } from "./phrases/format";
import phraseWasm from "./phrases/wasm/phrase_bg.wasm";
import { Installer } from "./install/installer";
import { compareVersions, type Catalogue, type CataloguePack } from "./install/catalogue";
import { mergeData, orderedIds, enabledInOrder, moveInOrder, reconcilePacks, type PluginData } from "./data";
import { LruCache } from "./pack/lru";
import type { Block } from "./pack/block";
import { Pack } from "./pack/pack";
import { wordId } from "./personal/note";

const RESCAN_AFTER_MS = 60 * 1000;
const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export default class OfflineDictionaryPlugin extends Plugin {
  data: PluginData = mergeData({});
  catalogue: Catalogue | undefined;
  phraseEntries: CataloguePack[] = [];
  personal!: PersonalDictionary;
  installer!: Installer;
  // One for each source, installed or not, in the order in which the view shows them.
  phrases: PhraseStore[] = [];
  private store!: PackStore;
  private installed = new Map<string, Pack>();
  private savedIds = new Set<string>();
  private lastScan = 0;
  // At most about 11 MB, and nothing once the dictionary has not been used for half a minute.
  private readonly cache = new LruCache<string, Promise<Block>>(16, 30_000);

  async onload(): Promise<void> {
    this.data = mergeData(await this.loadData());
    const pluginDir = this.manifest.dir ?? `.obsidian/plugins/${this.manifest.id}`;
    this.store = new PackStore(this.app.vault.adapter, pluginDir, this.cache);
    this.phrases = PHRASE_SOURCES.map((source) => new PhraseStore(source, this.app.vault.adapter, pluginDir, phraseWasm));
    this.installer = new Installer(this.store, this.phrases);
    this.personal = new PersonalDictionary(this.app, () => this.data.settings.personalPath);

    this.register(() => this.cache.clear());
    this.register(() => this.phrases.forEach((store) => store.close()));

    await this.rescan();
    await this.refreshSavedIds();

    this.registerView(VIEW_TYPE, (leaf: WorkspaceLeaf) => new DictionaryView(leaf, this));
    this.addRibbonIcon("book-open", "Open dictionary", () => void this.openView());
    this.addSettingTab(new DictionarySettingTab(this.app, this));

    this.addCommand({ id: "open-dictionary", name: "Open dictionary", callback: () => void this.openView() });
    this.addCommand({ id: "look-up-selection", name: "Look up selection", callback: () => void this.lookUpSelection() });
    this.addCommand({
      id: "save-selection",
      name: "Save selection to personal dictionary",
      callback: () => void this.saveSelection(),
    });
    this.registerEvent(this.app.workspace.on("editor-menu", (menu, editor, info) => this.addEditorMenu(menu, editor, info)));

    const watcher = new SelectionWatcher(this);
    watcher.attach(document);
    this.registerEvent(this.app.workspace.on("window-open", (_leaf, win) => watcher.attach(win.document)));

    this.registerEvent(this.app.vault.on("modify", (file) => this.onVaultFileChange(file)));
    this.registerEvent(this.app.vault.on("create", (file) => this.onVaultFileChange(file)));
    this.registerEvent(this.app.vault.on("delete", (file) => this.onVaultFileChange(file)));
    this.registerEvent(this.app.vault.on("rename", (file) => this.onVaultFileChange(file)));

    this.app.workspace.onLayoutReady(() => void this.maybeAutoCheck());
  }

  // Installed packs in the user's order (disabled ones included), as the settings list shows them.
  orderedInstalled(): Pack[] {
    return orderedIds(this.data, [...this.installed.keys()]).map((id) => this.installed.get(id)!);
  }

  // Enabled packs in the user's order. Lookups use these.
  enabledPacks(): Pack[] {
    return enabledInOrder(this.data, [...this.installed.keys()]).map((id) => this.installed.get(id)!);
  }

  installedIds(): string[] {
    return [...this.installed.keys()];
  }

  installedVersion(id: string): string | undefined {
    return this.installed.get(id)?.manifest.version;
  }

  isEnabled(id: string): boolean {
    return this.data.packs[id]?.enabled !== false;
  }

  catalogueEntry(id: string): CataloguePack | undefined {
    return this.catalogue?.packs.find((p) => p.id === id);
  }

  // Rescans the dictionaries folder and the phrase packs. Packs that arrived through sync appear here without any action.
  async rescan(): Promise<void> {
    this.lastScan = Date.now();
    this.installed = await this.store.scan();
    const before = JSON.stringify(this.data);
    this.data = reconcilePacks(this.data, [...this.installed.keys()]);
    if (JSON.stringify(this.data) !== before) await this.saveData(this.data);
    for (const store of this.phrases) {
      try {
        await store.scan();
      } catch (err) {
        // Dictionaries and the other source must work whatever is wrong with this one.
        console.error(`Offline Dictionary: could not read the sentences of ${store.source.name}`, err);
      }
    }
  }

  // Lookups call this, so a dictionary that a sync delivers while Obsidian runs is used without a restart.
  async rescanIfStale(): Promise<void> {
    if (this.installed.size === 0 || Date.now() - this.lastScan > RESCAN_AFTER_MS) await this.rescan();
  }

  // Obsidian calls this when a sync replaced data.json. Without it, the next save here would undo the other device's settings.
  async onExternalSettingsChange(): Promise<void> {
    this.data = mergeData(await this.loadData());
    await this.rescan();
    await this.refreshSavedIds();
    this.refreshView();
  }

  async setEnabled(id: string, enabled: boolean): Promise<void> {
    this.data.packs[id] = { enabled };
    await this.saveData(this.data);
  }

  async moveInstalled(id: string, delta: number): Promise<void> {
    const next = moveInOrder(orderedIds(this.data, this.installedIds()), id, delta);
    this.data.order = next;
    await this.saveData(this.data);
  }

  async removeInstalled(id: string): Promise<void> {
    await this.store.remove(id);
    delete this.data.packs[id];
    this.data.order = this.data.order.filter((x) => x !== id);
    await this.saveData(this.data);
    await this.rescan();
    this.refreshView();
  }

  // Downloads the catalogue. Returns how many installed dictionaries have a newer version.
  async checkCatalogue(): Promise<number> {
    const url = this.data.settings.catalogueUrl;
    this.catalogue = await this.installer.fetchCatalogue(url);
    // A catalogue of dictionaries alone is fine.
    this.phraseEntries = await this.installer.fetchPhraseEntries(url).catch(() => []);
    this.data.lastCatalogueCheck = Date.now();
    await this.saveData(this.data);
    this.refreshView();
    return this.updateCount();
  }

  isSaved(heading: string): boolean {
    return this.savedIds.has(wordId(heading));
  }

  async refreshSavedIds(): Promise<void> {
    this.savedIds = await this.personal.savedIds();
  }

  openDictionaryView(): DictionaryView | undefined {
    const leaf = this.app.workspace.getLeavesOfType(VIEW_TYPE)[0];
    return leaf?.view instanceof DictionaryView ? leaf.view : undefined;
  }

  refreshView(): void {
    this.openDictionaryView()?.refresh();
  }

  async openView(): Promise<DictionaryView | undefined> {
    const existing = this.app.workspace.getLeavesOfType(VIEW_TYPE)[0];
    const leaf = existing ?? this.app.workspace.getRightLeaf(false);
    if (!leaf) return undefined;
    if (!existing) await leaf.setViewState({ type: VIEW_TYPE, active: true });
    void this.app.workspace.revealLeaf(leaf);
    return leaf.view instanceof DictionaryView ? leaf.view : undefined;
  }

  openSettings(): void {
    const setting = (this.app as unknown as { setting: { open(): void; openTabById(id: string): void } }).setting;
    setting.open();
    setting.openTabById(this.manifest.id);
  }

  private async lookUpSelection(): Promise<void> {
    const found = this.currentSelection();
    if (!found) {
      new Notice("Select one to six words on one line, or put the cursor on a word.");
      return;
    }
    const view = await this.openView();
    void view?.lookup(found.text, found.origin, "new");
  }

  private async saveSelection(): Promise<void> {
    const found = this.currentSelection(false);
    if (!found) {
      new Notice("Select one to six words on one line first.");
      return;
    }
    const results = await lookupAll(this.enabledPacks(), found.text);
    await this.personal.save(found.text, results, found.origin);
    await this.refreshSavedIds();
    this.refreshView();
    new Notice(`Saved "${found.text}".`);
  }

  private addEditorMenu(menu: Menu, editor: Editor, _info: MarkdownView | MarkdownFileInfo): void {
    const text = cleanSelection(editor.getSelection());
    if (!text) return;
    const origin = this.editorOrigin(editor, text);
    menu.addItem((item) =>
      item
        .setTitle(`Look up "${text}"`)
        .setIcon("book-open")
        .onClick(async () => {
          const view = await this.openView();
          void view?.lookup(text, origin, "new");
        }),
    );
  }

  // The DOM selection first (Live Preview, Source, Reading view and PDF all have one), then the active
  // editor's selection, then the word under the cursor. The hidden editor of Reading view can hold a stale selection.
  private currentSelection(allowCursorWord = true): { text: string; origin: Origin | null } | null {
    const dom = this.domSelection();
    if (dom) return dom;
    const editor = this.app.workspace.activeEditor?.editor;
    if (!editor) return null;
    const text = cleanSelection(editor.getSelection());
    if (text) return { text, origin: this.editorOrigin(editor, text) };
    if (!allowCursorWord) return null;
    const cursor = editor.getCursor();
    const word = wordAt(editor.getLine(cursor.line), cursor.ch);
    return word ? { text: word, origin: this.editorOrigin(editor, word) } : null;
  }

  // A selection outside the dictionary view itself (typing in the search box is not a highlight).
  private domSelection(): { text: string; origin: Origin | null } | null {
    const sel = activeWindow.getSelection();
    if (!sel || sel.isCollapsed) return null;
    const anchor = sel.anchorNode;
    const el = anchor instanceof Element ? anchor : anchor?.parentElement;
    if (el?.closest(".od-view")) return null;
    const text = cleanSelection(sel.toString());
    if (!text) return null;
    return { text, origin: originFromDomSelection(this.app, sel, text) };
  }

  private editorOrigin(editor: Editor, text: string): Origin | null {
    const file = this.app.workspace.getActiveFile();
    if (!file) return null;
    const from = editor.getCursor("from");
    const line = editor.getLine(from.line);
    // With no selection the word around the cursor is looked up, so the text starts before the cursor.
    const start = editor.getSelection() === "" ? line.lastIndexOf(text, from.ch) : line.indexOf(text, from.ch);
    const sentence = start < 0 ? text : sentenceAround(line.slice(0, start), text, line.slice(start + text.length));
    return { sentence, sourcePath: file.path };
  }

  private async maybeAutoCheck(): Promise<void> {
    if (!this.data.settings.autoCheckUpdates) return;
    if (Date.now() - this.data.lastCatalogueCheck < WEEK_MS) return;
    try {
      const n = await this.checkCatalogue();
      if (n > 0) new Notice(`${n} dictionary update(s) available. Open the Offline Dictionary settings to install.`);
    } catch {
      // Automatic checks fail quietly. The settings button shows the error.
    }
  }

  private updateCount(): number {
    if (!this.catalogue) return 0;
    return this.catalogue.packs.filter((entry) => {
      const v = this.installedVersion(entry.id);
      return v !== undefined && compareVersions(entry.version, v) > 0;
    }).length;
  }

  private onVaultFileChange(file: TAbstractFile): void {
    if (file.path !== this.personal.path) return;
    void this.refreshSavedIds().then(() => this.openDictionaryView()?.onPersonalChanged());
  }
}
