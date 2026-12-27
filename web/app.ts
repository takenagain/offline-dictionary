import { NoWebAssemblyError, PhrasePack, type PhraseHit } from "../src/phrases/pack";

// Set by scripts/build-web.mjs. The folder has the version in its name, so a server may let browsers keep the files.
declare const PACK_FOLDER: string;

const PER_PAGE = 25;
const CACHE_BYTES = 8 * 1024 * 1024;
const TYPING_MS = 250;

const byId = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
const form = document.querySelector("form")!;
const input = byId<HTMLInputElement>("phrase");
const status = byId("status");
const lines = byId("lines");
const more = byId<HTMLButtonElement>("more");
const credit = byId("credit");

let pack: Promise<PhrasePack> | undefined;
let shown: string | undefined = "";
let turn = 0;
let typing = 0;

async function read(path: string): Promise<Uint8Array<ArrayBuffer>> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

function open(): Promise<PhrasePack> {
  pack ??= read("phrase.wasm").then((wasm) => PhrasePack.open(wasm, (name) => read(`${PACK_FOLDER}/${name}`), CACHE_BYTES));
  // After a failure the next search starts from the beginning.
  pack.catch(() => (pack = undefined));
  return pack;
}

function say(text: string, failed = false): void {
  status.textContent = text;
  status.classList.toggle("failed", failed);
}

async function search(phrase: string, offset: number): Promise<void> {
  const mine = ++turn;
  shown = phrase;
  if (offset === 0) more.hidden = true;
  more.disabled = true;
  if (phrase === "") {
    lines.replaceChildren();
    say("");
    return;
  }
  // Quick answers do not flash a message.
  const slow = window.setTimeout(() => mine === turn && say("Searching…"), 200);
  try {
    const answer = await (await open()).search(phrase, PER_PAGE, offset);
    if (mine !== turn) return;
    if ("error" in answer) {
      lines.replaceChildren();
      say(answer.error, true);
      return;
    }
    if (offset === 0) lines.replaceChildren();
    lines.append(...answer.hits.map(line));
    more.hidden = lines.childElementCount >= answer.total;
    more.disabled = false;
    say(answer.total === 0 ? "No sentence has this phrase. Try fewer words, or put * in place of one." : count(answer.total), answer.total === 0);
    const licence = Object.assign(document.createElement("a"), { href: answer.credit.licenseUrl, textContent: answer.credit.license });
    credit.replaceChildren(`${answer.credit.attribution} Licence: `, licence, ".");
    credit.hidden = false;
  } catch (err) {
    if (mine !== turn) return;
    console.error(err);
    if (offset === 0) lines.replaceChildren();
    more.disabled = false;
    say(
      err instanceof NoWebAssemblyError
        ? "This browser has WebAssembly turned off, and the search needs it. Lockdown Mode turns it off."
        : "The sentences could not be loaded. Check your connection and search again.",
      true,
    );
  } finally {
    window.clearTimeout(slow);
  }
}

function count(total: number): string {
  return total === 1 ? "1 sentence" : `${total.toLocaleString("en")} sentences`;
}

function line(hit: PhraseHit): HTMLLIElement {
  const [start, end] = hit.range;
  // Quotation marks, commas and full stops stay with the phrase when it stands in a column of its own.
  const before = hit.text.slice(0, start).search(/\S*$/);
  const after = end + hit.text.slice(end).search(/\s|$/);
  const span = (...content: (string | Node)[]): HTMLElement => {
    const el = document.createElement("span");
    el.append(...content);
    return el;
  };
  const mark = Object.assign(document.createElement("mark"), { textContent: hit.text.slice(start, end) });
  const source = Object.assign(document.createElement("a"), { href: hit.source, textContent: hit.author });
  source.setAttribute("aria-label", `Sentence by ${hit.author} on Tatoeba`);
  const phrase = span(hit.text.slice(before, start), mark, hit.text.slice(end, after));
  phrase.className = "phrase";
  const li = document.createElement("li");
  li.append(span(hit.text.slice(0, before)), phrase, span(hit.text.slice(after)), source);
  return li;
}

// The phrase is in the part of the address after #, which browsers do not send to the server.
function fromAddress(): void {
  const phrase = new URLSearchParams(location.hash.slice(1)).get("q")?.trim() ?? "";
  if (input.value.trim() !== phrase) input.value = phrase;
  document.title = phrase === "" ? "Kept Company" : `${phrase} · Kept Company`;
  if (phrase !== shown) void search(phrase, 0);
}

function fromInput(replace: boolean): void {
  window.clearTimeout(typing);
  const phrase = input.value.trim();
  const address = phrase === "" ? location.pathname : `#${new URLSearchParams({ q: phrase }).toString()}`;
  history[replace ? "replaceState" : "pushState"](null, "", address);
  fromAddress();
}

input.addEventListener("input", () => {
  window.clearTimeout(typing);
  typing = window.setTimeout(() => fromInput(true), TYPING_MS);
});
form.addEventListener("submit", (event) => {
  event.preventDefault();
  // Pressing Enter asks again, also after a failure.
  shown = undefined;
  fromInput(true);
});
more.addEventListener("click", () => void search(shown ?? "", lines.childElementCount));
window.addEventListener("hashchange", fromAddress);
fromAddress();
