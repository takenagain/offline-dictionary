import { requestUrl } from "obsidian";
import { parseCatalogue, isAllowedUrl, type Catalogue, type CataloguePack } from "./catalogue";
import { checkPackZip, sha256Hex } from "./zip";
import type { PackStore } from "../store";
import type { PhraseStore } from "../phrases/store";
import { openPhraseZip } from "../phrases/zip";
import { PHRASE_PACK_ID } from "../phrases/format";

export type InstallStage = "Downloading" | "Checking" | "Installing";

// Network access lives here. Every download is checked against the catalogue checksum before anything is written.
export class Installer {
  constructor(
    private readonly store: PackStore,
    private readonly phrases: PhraseStore,
  ) {}

  async fetchCatalogue(url: string): Promise<Catalogue> {
    if (!isAllowedUrl(url)) throw new Error("The catalogue URL must start with https://");
    const res = await requestUrl({ url, throw: true });
    return parseCatalogue(res.json);
  }

  // The phrase pack has its own list beside the catalogue: version 0.1.2 and older would show it as a dictionary.
  async fetchPhraseEntry(catalogueUrl: string): Promise<CataloguePack | undefined> {
    const list = await this.fetchCatalogue(new URL("phrases.json", catalogueUrl).href);
    return list.packs.find((p) => p.id === PHRASE_PACK_ID);
  }

  async installPhrases(source: CataloguePack | File, stage: (s: InstallStage) => void): Promise<void> {
    // Not instanceof: the settings can be a window of their own, with its own File class.
    const bytes = "arrayBuffer" in source ? new Uint8Array(await source.arrayBuffer()) : await this.download(source, stage);
    stage("Checking");
    const zip = openPhraseZip(bytes);
    stage("Installing");
    await this.phrases.install(zip);
  }

  async installFromCatalogue(entry: CataloguePack, stage: (s: InstallStage) => void): Promise<void> {
    const bytes = await this.download(entry, stage);
    const checked = checkPackZip(bytes, entry.id);
    stage("Installing");
    await this.store.install(checked);
  }

  async installFromFile(file: File, stage: (s: InstallStage) => void): Promise<string> {
    stage("Checking");
    const checked = checkPackZip(new Uint8Array(await file.arrayBuffer()));
    stage("Installing");
    await this.store.install(checked);
    return checked.manifest.id;
  }

  private async download(entry: CataloguePack, stage: (s: InstallStage) => void): Promise<Uint8Array> {
    stage("Downloading");
    const res = await requestUrl({ url: entry.url, throw: true });
    const bytes = new Uint8Array(res.arrayBuffer);
    stage("Checking");
    if ((await sha256Hex(bytes)) !== entry.sha256) {
      throw new Error("The download does not match the catalogue checksum. Nothing was installed.");
    }
    return bytes;
  }
}
