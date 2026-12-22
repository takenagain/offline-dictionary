import { App, Modal, Setting } from "obsidian";

// Resolves true when the user confirms, false when they cancel or close the dialog.
export function confirmDialog(app: App, title: string, message: string, confirmLabel: string): Promise<boolean> {
  return new Promise((resolve) => {
    const modal = new Modal(app);
    let answered = false;
    modal.titleEl.setText(title);
    modal.contentEl.createEl("p", { text: message });
    new Setting(modal.contentEl)
      .addButton((b) => b.setButtonText("Cancel").onClick(() => {
        answered = true;
        resolve(false);
        modal.close();
      }))
      .addButton((b) => b.setWarning().setButtonText(confirmLabel).onClick(() => {
        answered = true;
        resolve(true);
        modal.close();
      }));
    modal.onClose = () => {
      if (!answered) resolve(false);
    };
    modal.open();
  });
}
