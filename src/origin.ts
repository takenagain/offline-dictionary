import { App, FileView } from "obsidian";
import { sentenceAround } from "./lookup/selection";
import type { Origin } from "./personal/service";

const BLOCK_SELECTOR = "p, li, h1, h2, h3, h4, h5, h6, blockquote, td, th, dd, dt, .cm-line, .textLayer > div";

// Source note and sentence for a selection made in the DOM (Live Preview, Source, Reading view, PDF).
export function originFromDomSelection(app: App, sel: Selection, text: string): Origin | null {
  const node = sel.anchorNode;
  if (!node) return null;
  const file = fileContaining(app, node);
  if (!file) return null;
  const el = node instanceof Element ? node : node.parentElement;
  const block = el?.closest(BLOCK_SELECTOR) ?? el;
  return { sentence: sentenceAround(block?.textContent ?? text, text), sourcePath: file };
}

// The file whose view holds the node. Searches every leaf, so popout windows count.
export function fileContaining(app: App, node: Node): string | null {
  let found: string | null = null;
  app.workspace.iterateAllLeaves((leaf) => {
    if (found || !(leaf.view instanceof FileView) || !leaf.view.file) return;
    if (leaf.view.containerEl.contains(node)) found = leaf.view.file.path;
  });
  return found;
}
