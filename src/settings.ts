import { Notice, PluginSettingTab, Setting, type App } from "obsidian";
import type OfflineDictionaryPlugin from "./main";
import { groupByLanguage, compareVersions, type CataloguePack } from "./install/catalogue";
import type { InstallStage } from "./install/installer";
import type { Pack } from "./pack/pack";
import type { PhraseStore } from "./phrases/store";

type Status = { stage: InstallStage } | { error: string };

export class DictionarySettingTab extends PluginSettingTab {
  private readonly status = new Map<string, Status>();

  constructor(
    app: App,
    private readonly plugin: OfflineDictionaryPlugin,
  ) {
    super(app, plugin);
  }

  display(): void {
    this.render();
    void this.plugin.rescan().then(() => this.render());
  }

  private render(): void {
    const el = this.containerEl;
    el.empty();
    this.renderInstalled(el);
    this.renderCatalogue(el);
    this.renderPhrases(el);
    this.renderLookup(el);
  }

  private renderPhrases(el: HTMLElement): void {
    new Setting(el).setName("Example sentences").setHeading();
    for (const store of this.plugin.phrases) this.renderPhraseSource(el, store);
    const file = new Setting(el).setName("Install sentences from file").setDesc("Choose a .zip with sentences that you downloaded yourself.");
    this.fileButton(el, file, (chosen) => void this.installPhrases("phrase-file", chosen));
    this.renderStatus(file, "phrase-file");
  }

  private renderPhraseSource(el: HTMLElement, store: PhraseStore): void {
    const { source, status, manifest } = store;
    const entry = this.plugin.phraseEntries.find((e) => e.id === source.id);
    const newer = entry && (!manifest || compareVersions(entry.version, manifest.version) > 0) ? entry : undefined;
    const offer = newer ? `Version ${newer.version} is available, ${formatBytes(newer.zipBytes)}.` : "";
    const setting = new Setting(el).setName(source.name);
    if (manifest) {
      const parts = [`${manifest.sentences.toLocaleString()} sentences`, `version ${manifest.version}`, formatBytes(manifest.bytes), manifest.license];
      setting.setDesc([parts.join(" · "), offer].filter((x) => x !== "").join(". "));
    } else if (status === "incomplete") {
      setting.setDesc(["Still syncing or incomplete. Install it again if this stays.", offer].filter((x) => x !== "").join(" "));
    } else {
      setting.setDesc(`${source.about} ${offer || "Press Check for updates above to see if it can be downloaded."}`);
    }
    if (newer) setting.addButton((b) => b.setButtonText(manifest ? "Update" : "Install").setCta().onClick(() => void this.installPhrases(source.id, newer)));
    if (status !== "absent") {
      setting.addButton((b) =>
        b.setButtonText("Remove").setWarning().onClick(async () => {
          await store.remove();
          this.plugin.refreshView();
          this.render();
        }),
      );
    }
    this.renderStatus(setting, source.id);
  }

  private async installPhrases(key: string, source: CataloguePack | File): Promise<void> {
    await this.run(key, source.name, (stage) => this.plugin.installer.installPhrases(source, stage));
  }

  private renderInstalled(el: HTMLElement): void {
    new Setting(el).setName("Dictionaries").setHeading();
    const installed = this.plugin.orderedInstalled();
    if (installed.length === 0) {
      el.createEl("p", {
        cls: "setting-item-description",
        text: "No dictionaries installed yet. Install one from the list below, or from a zip file.",
      });
    }
    installed.forEach((pack, index) => this.renderInstalledPack(el, pack, index, installed.length));
  }

  private renderInstalledPack(el: HTMLElement, pack: Pack, index: number, count: number): void {
    const id = pack.id;
    const m = pack.manifest;
    const newer = this.plugin.catalogueEntry(id);
    const update = newer && compareVersions(newer.version, m.version) > 0 ? newer : undefined;
    const desc = [m.languageName, `version ${m.version}`, formatBytes(m.bytes), update ? `update ${update.version} available` : ""]
      .filter((x) => x !== "")
      .join(" · ");
    const setting = new Setting(el).setName(m.name).setDesc(desc);
    setting.addToggle((t) =>
      t.setValue(this.plugin.isEnabled(id)).setTooltip("Use in lookups").onChange(async (value) => {
        await this.plugin.setEnabled(id, value);
        this.plugin.refreshView();
      }),
    );
    setting.addExtraButton((b) =>
      b.setIcon("arrow-up").setTooltip("Move up").setDisabled(index === 0).onClick(async () => {
        await this.plugin.moveInstalled(id, -1);
        this.render();
      }),
    );
    setting.addExtraButton((b) =>
      b.setIcon("arrow-down").setTooltip("Move down").setDisabled(index === count - 1).onClick(async () => {
        await this.plugin.moveInstalled(id, 1);
        this.render();
      }),
    );
    if (update) setting.addButton((b) => b.setButtonText("Update").onClick(() => void this.install(update)));
    setting.addButton((b) =>
      b.setButtonText("Remove").setWarning().onClick(async () => {
        await this.plugin.removeInstalled(id);
        this.render();
      }),
    );
    this.renderStatus(setting, id);
  }

  private renderCatalogue(el: HTMLElement): void {
    new Setting(el).setName("Available dictionaries").setHeading();
    const catalogue = this.plugin.catalogue;
    if (!catalogue) {
      el.createEl("p", {
        cls: "setting-item-description",
        text: "Press Check for updates to load the list of dictionaries.",
      });
    } else {
      for (const group of groupByLanguage(catalogue.packs)) {
        el.createEl("h3", { text: group.languageName });
        for (const entry of group.packs) this.renderCatalogueEntry(el, entry);
      }
    }
    new Setting(el)
      .setName("Check for updates")
      .setDesc("Downloads the catalogue file from the catalogue URL below. Nothing else is sent.")
      .addButton((b) =>
        b.setButtonText("Check for updates").setCta().onClick(async () => {
          b.setDisabled(true);
          try {
            const n = await this.plugin.checkCatalogue();
            new Notice(n === 0 ? "All installed dictionaries are up to date." : `${n} dictionary update(s) available.`);
          } catch (err) {
            new Notice(`Could not check for updates: ${messageOf(err)}`);
          } finally {
            b.setDisabled(false);
            this.render();
          }
        }),
      );
    new Setting(el)
      .setName("Catalogue URL")
      .setDesc("The catalog.json file that lists available dictionaries.")
      .addText((t) =>
        t.setPlaceholder("https://…/catalog.json").setValue(this.plugin.data.settings.catalogueUrl).onChange(async (value) => {
          this.plugin.data.settings.catalogueUrl = value.trim();
          await this.plugin.saveData(this.plugin.data);
        }),
      );
    new Setting(el)
      .setName("Check for updates weekly")
      .setDesc("Off by default. When on, the catalogue file is downloaded at most once a week, when Obsidian starts.")
      .addToggle((t) =>
        t.setValue(this.plugin.data.settings.autoCheckUpdates).onChange(async (value) => {
          this.plugin.data.settings.autoCheckUpdates = value;
          await this.plugin.saveData(this.plugin.data);
        }),
      );
    this.renderInstallFromFile(el);
  }

  private renderCatalogueEntry(el: HTMLElement, entry: CataloguePack): void {
    const installed = this.plugin.installedVersion(entry.id);
    const same = installed === entry.version;
    const newer = installed !== undefined && compareVersions(entry.version, installed) > 0;
    const parts = [entry.version, formatBytes(entry.zipBytes), entry.license].filter((x): x is string => !!x && x !== "");
    const setting = new Setting(el).setName(entry.name).setDesc(parts.join(" · "));
    if (same) {
      setting.setDesc(`${parts.join(" · ")} · installed`);
    } else {
      setting.addButton((b) =>
        b.setButtonText(newer ? "Update" : "Install").setCta().onClick(() => void this.install(entry)),
      );
    }
    this.renderStatus(setting, entry.id);
  }

  private renderInstallFromFile(el: HTMLElement): void {
    const setting = new Setting(el).setName("Install from file").setDesc("Choose a dictionary .zip that you downloaded yourself.");
    this.fileButton(el, setting, (file) => void this.installFile(file));
    this.renderStatus(setting, "file");
  }

  private fileButton(el: HTMLElement, setting: Setting, use: (file: File) => void): void {
    const input = el.createEl("input", { attr: { type: "file", accept: ".zip", hidden: "" } });
    input.addEventListener("change", () => {
      const file = input.files?.[0];
      input.value = "";
      if (file) use(file);
    });
    setting.addButton((b) => b.setButtonText("Choose zip").onClick(() => input.click()));
  }

  private renderLookup(el: HTMLElement): void {
    new Setting(el).setName("Lookup").setHeading();
    new Setting(el)
      .setName("Look up highlighted text")
      .setDesc("While the dictionary view is open, a highlight of one to six words is looked up.")
      .addToggle((t) =>
        t.setValue(this.plugin.data.settings.lookupHighlights).onChange(async (value) => {
          this.plugin.data.settings.lookupHighlights = value;
          await this.plugin.saveData(this.plugin.data);
        }),
      );
    new Setting(el)
      .setName("Personal dictionary file")
      .setDesc("Vault path of the note that holds saved words. Created when the first word is saved.")
      .addText((t) =>
        t.setValue(this.plugin.data.settings.personalPath).onChange(async (value) => {
          this.plugin.data.settings.personalPath = value.trim() || "Personal dictionary.md";
          await this.plugin.saveData(this.plugin.data);
          await this.plugin.refreshSavedIds();
          this.plugin.refreshView();
        }),
      );
  }

  private renderStatus(setting: Setting, id: string): void {
    const s = this.status.get(id);
    if (!s) return;
    if ("error" in s) {
      setting.descEl.createDiv({ cls: "od-install-error", text: s.error });
    } else {
      setting.descEl.createDiv({ cls: "od-install-progress", text: `${s.stage}…` });
    }
  }

  private async install(entry: CataloguePack): Promise<void> {
    await this.run(entry.id, entry.name, (stage) => this.plugin.installer.installFromCatalogue(entry, stage));
  }

  private async installFile(file: File): Promise<void> {
    await this.run("file", file.name, (stage) => this.plugin.installer.installFromFile(file, stage).then(() => undefined));
  }

  private async run(key: string, name: string, work: (stage: (s: InstallStage) => void) => Promise<void>): Promise<void> {
    try {
      await work((stage) => {
        this.status.set(key, { stage });
        this.render();
      });
      this.status.delete(key);
      await this.plugin.rescan();
      this.plugin.refreshView();
      new Notice(`Installed ${name}.`);
    } catch (err) {
      this.status.set(key, { error: `Install failed: ${messageOf(err)}` });
    }
    this.render();
  }
}

export function formatBytes(n: number | undefined): string {
  if (n === undefined || !Number.isFinite(n)) return "";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

function messageOf(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}
