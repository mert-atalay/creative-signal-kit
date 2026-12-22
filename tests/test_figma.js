// Run with node tests/test_figma.js. No Figma session or third-party modules.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");
const manifest = JSON.parse(read("integrations/figma/manifest.json"));
const code = read("integrations/figma/" + manifest.main);
const html = read("integrations/figma/" + manifest.ui);
const sample = JSON.parse(read("examples/design.json"));

function mock() {
  const original = Object.freeze({ absoluteBoundingBox: { x: 300, width: 200 } });
  const page = { id: "test", name: "Sandbox", children: [original], selection: [original] };
  const messages = [];
  const fonts = new Set();
  let images = 0;
  function create(type) {
    const node = {
      type, parent: page, children: [], width: 100, height: 100,
      resize(w, h) { this.width = w; this.height = h; },
      remove() {
        this.parent.children.splice(this.parent.children.indexOf(this), 1);
        this.removed = true;
      },
      appendChild(node) {
        node.remove();
        node.removed = false;
        node.parent = this;
        this.children.push(node);
      }
    };
    if (type === "TEXT") {
      Object.defineProperties(node, {
        characters: {
          set(value) {
            assert(fonts.has(this.fontName.style));
            this.copy = value;
          },
          get() { return this.copy; }
        },
        width: {
          set(v) { this.wrap = v; },
          get() { return this.textAutoResize === "HEIGHT" ? this.wrap :
            Math.max(1, this.characters.length * this.fontSize * 0.56); }
        },
        height: {
          set(_) {},
          get() {
            return Math.ceil(this.characters.length * this.fontSize * 0.56 / this.width)
              * this.fontSize * this.lineHeight.value / 100;
          }
        }
      });
    }
    page.children.push(node);
    return node;
  }
  const figma = {
    currentPage: page, viewport: { center: { x: 0, y: 0 }, scrollAndZoomIntoView() {} },
    loadFontAsync: async font => fonts.add(font.style),
    showUI() {}, closePlugin() { this.closed = true; },
    ui: { postMessage: item => messages.push(item) },
    base64Decode: data => Buffer.from(data, "base64"),
    createRectangle: () => create("RECTANGLE"), createFrame: () => create("FRAME"),
    createText: () => create("TEXT"), createImage: () => ({ hash: ++images })
  };
  vm.runInNewContext(code, { figma, __html__: html });
  return {
    figma, page, original, messages, fonts, images: () => images,
    inspect: (kit, ticket = 1) => figma.ui.onmessage({ type: "inspect", ticket, raw: JSON.stringify(kit) }),
    create: (ticket = 1) => figma.ui.onmessage({ type: "create", ticket })
  };
}

async function main() {
  assert.deepEqual(manifest.networkAccess, { allowedDomains: ["none"] });
  assert.equal(manifest.documentAccess, "dynamic-page");
  assert.doesNotMatch(html + code, /fetch\(|innerHTML|localStorage|createImageAsync|XMLHttpRequest/);
  new vm.Script(html.split("<script>")[1].split("</script>")[0]);
  const m = mock();
  await m.create();
  await m.inspect(sample);
  assert.equal(m.messages[0].type, "ready");
  assert.equal(m.messages[0].count, 3);
  await m.create(999);
  assert.deepEqual(m.page.children, [m.original]);
  assert.equal(m.images(), 0);
  assert.equal(m.fonts.size, 0);
  await m.create();
  assert.equal(m.figma.closed, true);
  assert.deepEqual([...m.page.selection].map(f => f.name), ["pull-v2-1", "pull-v2-2", "bike-v2-1"]);
  const primary = m.page.children.filter(n => n.type === "TEXT");
  assert.deepEqual(primary.map(n => n.characters), sample.drafts.map(d => d.primary));
  for (const f of m.page.selection) {
    const layer = name => f.children.find(n => n.name === name);
    assert(f.x > 500);
    assert.equal(f.width, 1080);
    assert.equal(f.height, 1350);
    assert.equal(layer("Photo").fills[0].type, "IMAGE");
    assert.equal(layer("Photo").height, f.name.startsWith("pull") ? 810 : 1350);
    assert.equal(layer("Brand name").characters, sample.brand);
    assert.equal(layer("Headline").type, "TEXT");
    assert.equal(layer("CTA").type, "TEXT");
    assert.equal(layer("CTA background").type, "RECTANGLE");
  }
  const before = m.page.children.length;
  await m.create();
  assert.equal(m.page.children.length, before);

  for (const change of [
    (d, kit) => kit.schema = "bad", d => d.extra = true, d => d.width = 4097, d => d.height = 319,
    d => d.cta = "", d => d.primary = "p".repeat(2001), d => d.headline = "h".repeat(181),
    d => d.logo = "https://example.invalid/photo", d => d.host = "example.invalid?query",
    d => d.images = [], d => d.images = Array(21).fill(null),
    d => d.images = ["data:image/jpeg;base64,AAAA"], d => d.revision = "../../bad",
    d => d.revision = d.source, d => d.revision = "bike-v2",
    (d, kit) => kit.palette = ["bad"], (d, kit) => kit.drafts = Array(81).fill(d)
  ]) {
    const n = mock();
    const kit = JSON.parse(JSON.stringify(sample));
    change(kit.drafts[0], kit);
    await n.inspect(sample);
    await n.inspect(kit, 2);
    assert.equal(n.messages[1].type, "error");
    await n.create();
    await n.create(2);
    assert.deepEqual(n.page.children, [n.original]);
  }

  for (const layout of ["split", "overlay", "type"]) {
    const n = mock();
    const draft = Object.assign({}, sample.drafts[0], {
      layout, width: 320, height: 320, images: [null], cta: "A".repeat(60), headline: "H".repeat(180),
      logo: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAFUlEQVR4nGM8cTLlPwMDAwMTiABhAC3cAvipFr2DAAAAAElFTkSuQmCC"
    });
    await n.inspect({ ...sample, palette: ["#FFFEEE"], drafts: [draft] });
    await n.create();
    const layers = n.page.selection[0].children;
    assert.equal(layers.find(l => l.name === "Logo").fills[0].scaleMode, "FIT");
    for (const l of layers) {
      assert(l.x >= 0 && l.y >= 0 && l.x + l.width <= 320.01 && l.y + l.height <= 320.01);
    }
  }

  for (const failure of ["image", "page", "font", "draw"]) {
    const n = mock();
    await n.inspect(sample);
    if (failure === "image") {
      n.figma.createImage = () => { throw Error("private"); };
    } else if (failure === "draw") {
      const create = n.figma.createRectangle;
      n.figma.createRectangle = () => {
        if (n.page.children.length > 2) throw Error("private");
        return create();
      };
    } else if (failure === "font") n.figma.loadFontAsync = async () => { throw Error("private"); };
    else n.figma.currentPage = { id: "different" };
    await n.create();
    assert.equal(n.messages[1].type, "error");
    assert(!n.messages[1].message.includes("private"));
    assert.deepEqual(n.page.children, [n.original]);
  }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
