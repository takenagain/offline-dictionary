import type OfflineDictionaryPlugin from "./main";
import { cleanSelection } from "./lookup/selection";
import { originFromDomSelection } from "./origin";

export const HIGHLIGHT_DELAY_MS = 300;

// Watches DOM selections in the main window and in popouts. Looks up highlights only while the view is open.
export class SelectionWatcher {
  private timer = 0;

  constructor(private readonly plugin: OfflineDictionaryPlugin) {}

  attach(doc: Document): void {
    this.plugin.registerDomEvent(doc, "selectionchange", () => this.schedule(doc));
  }

  private schedule(doc: Document): void {
    window.clearTimeout(this.timer);
    this.timer = window.setTimeout(() => this.check(doc), HIGHLIGHT_DELAY_MS);
  }

  private check(doc: Document): void {
    if (!this.plugin.data.settings.lookupHighlights) return;
    const view = this.plugin.openDictionaryView();
    if (!view) return;
    const sel = doc.defaultView?.getSelection();
    if (!sel || sel.isCollapsed) return;
    if (view.containsNode(sel.anchorNode) || view.containsNode(sel.focusNode)) return;
    const text = cleanSelection(sel.toString());
    if (!text) return;
    view.lookupHighlight(text, originFromDomSelection(this.plugin.app, sel, text));
  }
}
