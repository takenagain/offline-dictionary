// Test vault only. Asks the installed Offline Dictionary the questions in expected.json and writes a report note.
const { Notice, Platform, Plugin, apiVersion } = require("obsidian");

module.exports = class extends Plugin {
  onload() {
    this.addCommand({ id: "run", name: "Run the phrase test", callback: () => void this.run() });
    this.addRibbonIcon("test-tube", "Run the phrase test", () => void this.run());
  }

  async run() {
    new Notice("Phrase test started. It takes about a minute.");
    const lines = [];
    let failed = 0;
    const check = (name, ok, detail = "") => {
      if (!ok) failed++;
      lines.push(`- ${ok ? "pass" : "**FAIL**"}: ${name}${detail ? ` (${detail})` : ""}`);
    };
    try {
      await this.checks(check);
    } catch (err) {
      check("the test ran to its end", false, String(err?.stack ?? err));
    }
    const result = failed === 0 ? "PASS" : `FAIL (${failed})`;
    const device = Platform.isIosApp ? (Platform.isTablet ? "iPad" : "iPhone") : Platform.isAndroidApp ? "Android" : "desktop";
    const head = [
      `# Phrase test: ${result}`, "",
      `- Device: ${device}, Obsidian ${apiVersion}, ${navigator.userAgent}`,
      `- WebAssembly: ${typeof WebAssembly === "undefined" ? "no" : "yes"}`,
      `- Network: ${navigator.onLine ? "on (turn on airplane mode for the real test)" : "off"}`,
      `- Offline Dictionary: ${this.dictionary()?.manifest.version}`, "",
    ];
    const report = [...head, ...lines, ""].join("\n");
    const path = `Phrase test ${device} ${new Date().toISOString().slice(0, 19).replace(/:/g, "-")}.md`;
    await this.app.vault.create(path, report);
    await this.app.workspace.openLinkText(path, "", true);
    new Notice(`Phrase test: ${result}`, 0);
    return report;
  }

  dictionary() {
    return this.app.plugins.plugins["offline-dictionary"];
  }

  async checks(check) {
    const plugin = this.dictionary();
    check("Offline Dictionary is on", !!plugin);
    if (!plugin) return;
    const view = await plugin.openView();
    const body = () => view.containerEl.querySelector(".od-body");
    const settled = async () => {
      for (let i = 0; i < 100 && body().textContent.includes("Searching…"); i++) await new Promise((r) => setTimeout(r, 50));
    };

    await view.lookup("ran", null, "new");
    check("dictionary lookup", body().textContent.includes("move fast on foot"));
    await view.lookup("enjoy your time off", null, "new");
    await settled();
    const examples = body().querySelector(".od-examples")?.textContent ?? "";
    if (typeof WebAssembly === "undefined") {
      check("without WebAssembly the view says so", examples.includes("Lockdown Mode"));
      return;
    }
    check("the view shows the example phrase", examples.includes("2 sentences") && examples.includes("Did you enjoy your time off?"));
    await view.lookup("two weeks notice", null, "new");
    await settled();
    const credits = [...body().querySelectorAll(".od-examples a")].map((a) => a.href);
    check("a sentence of Workplace links to its author, post and licence", ["https://workplace.stackexchange.com/users/", "https://workplace.stackexchange.com/a/", "https://creativecommons.org/licenses/by-sa/"].every((start) => credits.some((href) => href.startsWith(start))));
    const mark = body().querySelector(".od-examples mark");
    check("the match is marked", /^two[ -]weeks'? notice$/i.test(mark?.textContent));
    const color = mark ? getComputedStyle(mark).backgroundColor : "none";
    check("the mark can be seen", !["none", "transparent", "rgba(0, 0, 0, 0)"].includes(color), color);

    const expected = JSON.parse(await this.app.vault.adapter.read(`${this.manifest.dir}/expected.json`));
    const storeOf = (id) => plugin.phrases.find(({ source }) => source.id === id);
    const first = [], again = [];
    let same = 0;
    for (const { pack, question, answer } of expected) {
      const store = storeOf(pack);
      // Starts the pack again, so that every file comes from storage.
      store.close();
      let start = performance.now();
      const got = JSON.stringify(await store.search(...question));
      first.push(performance.now() - start);
      start = performance.now();
      await store.search(...question);
      again.push(performance.now() - start);
      if (got === answer) same++;
      else check(`answer of ${pack} to ${JSON.stringify(question)}`, false, got.slice(0, 200));
    }
    const span = (times) => `${Math.min(...times).toFixed(0)} to ${Math.max(...times).toFixed(0)} ms`;
    check("answers equal those of the HTTP service", same === expected.length, `${same} of ${expected.length}`);
    check("first search under 500 ms", Math.max(...first) < 500, `${span(first)}; repeat ${span(again)}`);

    const words = "the of to and a in is it you that he was for on are with as his they be at one have this from".split(" ");
    const start = performance.now();
    for (let i = 0; i < 300; i++) await plugin.phrases[i % 2].search(`${words[(i * 7) % 25]} ${words[(i * 11) % 25]}`, 10, 0);
    check("300 more searches", JSON.stringify(await storeOf(expected[0].pack).search(...expected[0].question)) === expected[0].answer, `${((performance.now() - start) / 1000).toFixed(1)} s`);
    await view.lookup("ran", null, "new");
    check("dictionary lookup afterwards", body().textContent.includes("move fast on foot"));
  }
};
