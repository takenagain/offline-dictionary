import { App, FileView } from "obsidian";
import { sentenceAround } from "./lookup/selection";
import type { Origin } from "./personal/service";

// A PDF page is one block: its text layer holds a separate element per word or line.
const BLOCK_SELECTOR = "p, li, h1, h2, h3, h4, h5, h6, blockquote, td, th, dd, dt, .cm-line, .textLayer";

// Source note and sentence for a selection made in the DOM (Live Preview, Source, Reading view, PDF).
export function originFromDomSelection(app: App, sel: Selection, text: string): Origin | null {
  const node = sel.anchorNode;
  if (!node) return null;
  const file = fileContaining(app, node);
  if (!file) return null;
  const el = node instanceof Element ? node : node.parentElement;
  const block = el?.closest(BLOCK_SELECTOR) ?? el;
  return { sentence: block ? sentenceInBlock(block, sel.getRangeAt(0)) : text, sourcePath: file };
}

function sentenceInBlock(block: Element, selected: Range): string {
  const before = selected.cloneRange();
  before.selectNodeContents(block);
  const after = before.cloneRange();
  before.setEnd(selected.startContainer, selected.startOffset);
  after.setStart(selected.endContainer, selected.endOffset);
  return sentenceAround(textOf(before), selected.toString(), textOf(after));
}

// Range text with line breaks as spaces, so the last word of one PDF line does not run into the next.
function textOf(range: Range): string {
  const part = range.cloneContents();
  for (const br of Array.from(part.querySelectorAll("br"))) br.replaceWith(" ");
  return part.textContent ?? "";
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
