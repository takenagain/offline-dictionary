import { creditLinks, NoWebAssemblyError, PhrasePack, type PhraseHit } from "../src/phrases/pack";

// Set by scripts/build-web.mjs. Each folder has the version in its name, so a server may let browsers keep the files.
declare const PACKS: { id: string; name: string; folder: string }[];

const PER_PAGE = 25;
const CACHE_BYTES = 8 * 1024 * 1024;
const TYPING_MS = 250;

const form = document.querySelector("form")!;
const input = document.querySelector<HTMLInputElement>("#phrase")!;

let wasm: Promise<Uint8Array<ArrayBuffer>> | undefined;
let shown: string | undefined = "";
let typing = 0;

async function read(path: string): Promise<Uint8Array<ArrayBuffer>> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

function element<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]>, ...content: (string | Node)[]): HTMLElementTagNameMap[K] {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...content);
  return el;
}

// The part of the page for one pack: how many sentences, the sentences, and their credit.
class Results {
  private readonly status = element("p", { className: "status" });
  private readonly lines = element("ol", { className: "lines" });
  private readonly more = element("button", { type: "button", hidden: true }, "Show more sentences");
  private readonly credit = element("p", { className: "credit", hidden: true });
  private readonly section = element("section", {}, this.status, this.lines, this.more, this.credit);
  // Every pack after the first one is searched only when its box is ticked.
  readonly box: HTMLInputElement | undefined;
  private pack: Promise<PhrasePack> | undefined;
  private phrase = "";
  private turn = 0;

  constructor(
    readonly id: string,
    private readonly name: string,
    private readonly folder: string,
    optional: boolean,
  ) {
    this.section.setAttribute("aria-label", name);
    this.status.setAttribute("role", "status");
    // Safari drops the list role of a list without markers.
    this.lines.setAttribute("role", "list");
    this.more.addEventListener("click", () => void this.search(this.phrase, this.lines.childElementCount));
    document.querySelector("#results")!.append(this.section);
    if (!optional) return;
    this.box = element("input", { type: "checkbox" });
    this.box.addEventListener("change", () => fromInput(true));
    document.querySelector("#also")!.append(element("label", {}, this.box, `Also search ${name}`));
  }

  async search(phrase: string, offset: number): Promise<void> {
    const mine = ++this.turn;
    this.phrase = phrase;
    if (offset === 0) {
      this.more.hidden = true;
      this.credit.hidden = true;
    }
    this.more.disabled = true;
    if (phrase === "") {
      this.lines.replaceChildren();
      this.say("");
      return;
    }
    // Quick answers do not flash a message.
    const slow = window.setTimeout(() => mine === this.turn && this.say("Searching…"), 200);
    try {
      const answer = await (await this.open()).search(phrase, PER_PAGE, offset);
      if (mine !== this.turn) return;
      if (offset === 0) this.lines.replaceChildren();
      if ("error" in answer) {
        this.say(answer.error, true);
        return;
      }
      const { total, hits, credit } = answer;
      this.lines.append(...hits.map(line));
      this.more.hidden = this.lines.childElementCount >= total;
      this.more.disabled = false;
      if (total === 0) this.say(`${this.name} has no sentence with this phrase. Try fewer words, or put * in place of one.`, true);
      else this.say(`${total.toLocaleString("en")} ${total === 1 ? "sentence" : "sentences"} from ${this.name}`);
      this.credit.replaceChildren(`${credit.attribution} Licence: `, element("a", { href: credit.licenseUrl }, credit.license), ".");
      this.credit.hidden = false;
    } catch (err) {
      if (mine !== this.turn) return;
      console.error(err);
      if (offset === 0) this.lines.replaceChildren();
      this.more.disabled = false;
      this.say(
        err instanceof NoWebAssemblyError
          ? "This browser has WebAssembly turned off, and the search needs it. Lockdown Mode turns it off."
          : `The sentences from ${this.name} could not be loaded. Check your connection and search again.`,
        true,
      );
    } finally {
      window.clearTimeout(slow);
    }
  }

  private open(): Promise<PhrasePack> {
    wasm ??= read("phrase.wasm");
    // After a failure the next search starts from the beginning.
    wasm.catch(() => (wasm = undefined));
    this.pack ??= wasm.then((bytes) => PhrasePack.open(bytes, (name) => read(`${this.folder}/${name}`), CACHE_BYTES));
    this.pack.catch(() => (this.pack = undefined));
    return this.pack;
  }

  private say(text: string, failed = false): void {
    this.status.textContent = text;
    this.status.classList.toggle("failed", failed);
  }
}

function line(hit: PhraseHit): HTMLLIElement {
  const [start, end] = hit.range;
  // Quotation marks, commas and full stops stay with the phrase when it stands in a column of its own.
  const before = hit.text.slice(0, start).search(/\S*$/);
  const after = end + hit.text.slice(end).search(/\s|$/);
  const mark = element("mark", {}, hit.text.slice(start, end));
  const links = creditLinks(hit).map(({ text, href, label }) => {
    const a = element("a", { href }, text);
    if (label !== undefined) a.setAttribute("aria-label", label);
    return a;
  });
  return element(
    "li",
    {},
    element("span", {}, hit.text.slice(0, before)),
    element("span", { className: "phrase" }, hit.text.slice(before, start), mark, hit.text.slice(end, after)),
    element("span", {}, hit.text.slice(after)),
    element("cite", {}, ...links.flatMap((a, i) => (i === 0 ? [a] : [" ", a]))),
  );
}

const results = PACKS.map(({ id, name, folder }, i) => new Results(id, name, folder, i > 0));

// The phrase is in the part of the address after #, which browsers do not send to the server.
function fromAddress(): void {
  const address = new URLSearchParams(location.hash.slice(1));
  const phrase = address.get("q")?.trim() ?? "";
  if (input.value.trim() !== phrase) input.value = phrase;
  document.title = phrase === "" ? "Kept Company" : `${phrase} · Kept Company`;
  // An address without a phrase says nothing about the boxes.
  if (phrase !== "") for (const { box, id } of results) if (box) box.checked = address.getAll("also").includes(id);
  const asked = [phrase, ...results.filter(({ box }) => box?.checked).map(({ id }) => id)].join("\n");
  if (asked === shown) return;
  shown = asked;
  for (const r of results) void r.search(r.box?.checked === false ? "" : phrase, 0);
}

function fromInput(replace: boolean): void {
  window.clearTimeout(typing);
  const phrase = input.value.trim();
  const also = results.filter(({ box }) => box?.checked).map(({ id }) => ["also", id]);
  const address = phrase === "" ? location.pathname : `#${new URLSearchParams([["q", phrase], ...also]).toString()}`;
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
// The examples below the field keep the boxes as they are.
document.querySelector<HTMLElement>("#hint")!.addEventListener("click", (event) => {
  const link = (event.target as Element).closest("a");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
  event.preventDefault();
  input.value = new URLSearchParams(link.hash.slice(1)).get("q") ?? "";
  fromInput(false);
});
window.addEventListener("hashchange", fromAddress);
fromAddress();
