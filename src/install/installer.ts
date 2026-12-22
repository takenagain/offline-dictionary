import { requestUrl } from "obsidian";
import { parseCatalogue, isAllowedUrl, type Catalogue, type CataloguePack } from "./catalogue";
import { checkPackZip, sha256Hex } from "./zip";
import type { PackStore } from "../store";

export type InstallStage = "Downloading" | "Checking" | "Installing";

// Network access lives here. Every download is checked against the catalogue checksum before anything is written.
export class Installer {
  constructor(private readonly store: PackStore) {}

  async fetchCatalogue(url: string): Promise<Catalogue> {
    if (!isAllowedUrl(url)) throw new Error("The catalogue URL must start with http:// or https://");
    const res = await requestUrl({ url, throw: true });
    return parseCatalogue(res.json);
  }

  async installFromCatalogue(entry: CataloguePack, stage: (s: InstallStage) => void): Promise<void> {
    stage("Downloading");
    const res = await requestUrl({ url: entry.url, throw: true });
    const bytes = new Uint8Array(res.arrayBuffer);
    stage("Checking");
    if ((await sha256Hex(bytes)) !== entry.sha256) {
      throw new Error("The download does not match the catalogue checksum. Nothing was installed.");
    }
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
}
