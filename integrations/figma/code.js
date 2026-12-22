// Development plugin for Figma Design. No dependencies, storage or remote assets.
const MAX_FILE = 32 * 1024 * 1024;
const MAX_IMAGE = 8 * 1024 * 1024;
const MAX_FRAMES = 80;
const ID = /^[a-z][a-z0-9_-]{0,70}$/;
const HOST = /^[a-z0-9-]+(\.[a-z0-9-]+)+$/;
const REGULAR = { family: "Inter", style: "Regular" };
const BOLD = { family: "Inter", style: "Bold" };
const WHITE = "#FFFFFF";
const BLACK = "#000000";

class InputError extends Error {}

function check(condition, message) {
  if (!condition) throw new InputError(message);
}

function fields(record, names) {
  check(record && typeof record === "object" && !Array.isArray(record) &&
    Object.keys(record).length === names.length &&
    names.every(key => Object.prototype.hasOwnProperty.call(record, key)),
    "Unexpected fields. Choose a complete design-v1 file.");
}

function copy(value, max, name, multiline) {
  check(typeof value === "string" && value.length <= 2 * max &&
    value.trim() && Array.from(value).length <= max &&
    !/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u202a-\u202e\u2066-\u2069]/.test(value) &&
    (multiline || !/[\r\n\t\u2028\u2029]/.test(value)),
    "Check " + name + " and its length (1–" + max + " characters).");
}

// Decode and verify signatures locally. Figma only receives bytes after confirmation.
function imageBytes(value, kind) {
  if (value === null) return null;
  const prefix = "data:image/" + kind + ";base64,";
  const message = "Use embedded " + kind.toUpperCase() + " images up to 8 MiB each, or null.";
  check(typeof value === "string" && value.startsWith(prefix), message);
  const data = value.slice(prefix.length);
  check(data.length <= 4 * Math.ceil(MAX_IMAGE / 3) && data.length % 4 === 0 &&
    /^[A-Za-z0-9+/]+={0,2}$/.test(data), message);
  let bytes;
  try {
    bytes = figma.base64Decode(data);
  } catch (_) {
    throw new InputError(message);
  }
  const header = kind === "png" ? [137, 80, 78, 71, 13, 10, 26, 10] : [255, 216, 255];
  check(bytes.length <= MAX_IMAGE && header.every((b, i) => bytes[i] === b), message);
  return bytes;
}

function validate(raw) {
  check(typeof raw === "string" && raw.length <= MAX_FILE, "Choose a JSON file up to 32 MiB.");
  let kit;
  try {
    kit = JSON.parse(raw);
  } catch (_) {
    throw new InputError("Could not parse the selected JSON.");
  }
  fields(kit, ["schema", "brand", "palette", "drafts"]);
  check(kit.schema === "creative-signal/design-v1", "Choose a design-v1 handoff.");
  copy(kit.brand, 120, "brand name");
  check(Array.isArray(kit.palette) && kit.palette.length >= 1 && kit.palette.length <= 10 &&
    kit.palette.every(c => typeof c === "string" && /^#[0-9a-f]{6}$/i.test(c)),
    "Choose a palette of 1–10 six-digit hex colours.");
  check(Array.isArray(kit.drafts) && kit.drafts.length && kit.drafts.length <= MAX_FRAMES,
    "Include between 1 and 80 drafts.");
  let count = 0;
  const revisions = new Set();
  for (const d of kit.drafts) {
    fields(d, ["source", "revision", "location", "placement", "host", "headline", "primary",
      "cta", "width", "height", "layout", "images", "logo"]);
    for (const key of ["source", "revision", "location", "placement"]) {
      check(typeof d[key] === "string" && ID.test(d[key]), "Check draft identifiers.");
    }
    check(!revisions.has(d.revision), "Use a unique revision for each draft.");
    revisions.add(d.revision);
    check(typeof d.host === "string" && d.host.length <= 253 && HOST.test(d.host),
      "Use the destination hostname only.");
    copy(d.headline, 180, "headline");
    copy(d.primary, 2000, "primary copy", true);
    copy(d.cta, 60, "CTA");
    check(["split", "overlay", "type"].includes(d.layout), "Unknown layout.");
    check([d.width, d.height].every(n => Number.isInteger(n) && n >= 320 && n <= 4096),
      "Frame sides must be between 320 and 4096 pixels.");
    check(Array.isArray(d.images) && d.images.length && d.images.length <= 20,
      "Include 1–20 images or null placeholders per draft.");
    count += d.images.length;
    check(count <= MAX_FRAMES, "Split the file into batches of 80 frames or fewer.");
    d.images = d.images.map(value => imageBytes(value, "jpeg"));
    d.logo = imageBytes(d.logo, "png");
  }
  check(kit.drafts.every(d => !revisions.has(d.source)), "Use fresh IDs for all revisions.");
  return { kit, count };
}

function rgb(hex) {
  const value = parseInt(hex.slice(1), 16);
  return { r: (value >> 16) / 255, g: ((value >> 8) & 255) / 255, b: (value & 255) / 255 };
}

function luminance(hex) {
  const { r, g, b } = rgb(hex);
  const linear = v => v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
}

function ink(background, preferred) {
  const l = luminance(background);
  if (preferred) {
    const p = luminance(preferred);
    if ((Math.max(l, p) + 0.05) / (Math.min(l, p) + 0.05) >= 4.5) return preferred;
  }
  return l > 0.179 ? BLACK : WHITE;
}

const solid = hex => [{ type: "SOLID", color: rgb(hex) }];

function imageFill(bytes, mode) {
  if (!bytes) return null;
  try {
    return [{ type: "IMAGE", imageHash: figma.createImage(bytes).hash, scaleMode: mode }];
  } catch (_) {
    throw new InputError("An image could not be read. Re-export it at 4096 px or less per side.");
  }
}

function rectangle(frame, name, x, y, width, height, fills, radius) {
  const node = figma.createRectangle();
  frame.appendChild(node);
  node.name = name;
  node.resize(width, height);
  node.x = x;
  node.y = y;
  node.fills = fills;
  node.cornerRadius = radius || 0;
  return node;
}

// Ask the editor to measure the actual glyphs. Keep short labels at natural width.
function textNode(node, name, value, color, font, size, width, height, inline) {
  node.fontName = font;
  node.fontSize = Math.floor(size);
  node.lineHeight = { unit: "PERCENT", value: font === REGULAR ? 140 : 110 };
  node.fills = solid(color);
  node.textAutoResize = "WIDTH_AND_HEIGHT";
  node.characters = value;
  node.name = name;
  if (!inline || node.width > width) {
    node.resize(width, 1);
    node.textAutoResize = "HEIGHT";
  }
  if (node.height > height) {
    let low = 1;
    let high = node.fontSize;
    while (low < high) {
      const mid = Math.ceil((low + high) / 2);
      node.fontSize = mid;
      if (node.height <= height) low = mid;
      else high = mid - 1;
    }
    node.fontSize = low;
    check(node.height <= height, "Shorten the copy or use a larger frame.");
  }
  return node;
}

function draw(frame, kit, d, image, logo) {
  const { width: w, height: h, layout } = d;
  const u = Math.min(w, h);
  const pad = 0.06 * u;
  const [base, light, accent] = kit.palette;
  const foreground = ink(base, light);
  const highlight = accent || foreground;
  const type = layout === "type";
  const overlay = layout === "overlay";
  const child = () => {
    const node = figma.createText();
    frame.appendChild(node);
    return node;
  };

  frame.resize(w, h);
  frame.clipsContent = true;
  frame.fills = solid(base);
  if (!type) {
    rectangle(frame, "Photo", 0, 0, w, overlay ? h : 0.6 * h, image || solid(foreground));
    if (overlay) {
      rectangle(frame, "Shade", 0, 0, w, h, [{
        type: "GRADIENT_LINEAR",
        gradientTransform: [[0, 1, 0], [-1, 0, 1]],
        gradientStops: [[0, 0.2], [0.32, 0.25], [0.58, 0.76], [1, 0.88]].map(
          ([position, a]) => ({ position, color: { r: 0, g: 0, b: 0, a } }))
      }]);
    }
  } else if (image) {
    rectangle(frame, "Photo", w - pad - 0.32 * u, pad, 0.32 * u, 0.22 * u, image, 0.024 * u);
  }

  const lockup = rectangle(frame, "Brand background", pad, pad, 0.28 * u, 0.09 * u,
    solid(logo ? WHITE : base), 0.014 * u);
  if (logo) {
    rectangle(frame, "Logo", pad + 0.02 * u, pad + 0.012 * u, 0.24 * u, 0.066 * u, logo);
  } else {
    const brand = textNode(child(), "Brand name", kit.brand, foreground, BOLD,
      0.039 * u, 0.43 * u, 0.066 * u, true);
    lockup.resize(brand.width + 0.05 * u, lockup.height);
    brand.x = type ? pad : pad + 0.025 * u;
    brand.y = pad + (lockup.height - brand.height) / 2;
    if (type) lockup.remove();
  }

  const buttonHeight = 0.105 * u;
  const buttonY = h - pad - buttonHeight;
  const button = rectangle(frame, "CTA background", pad, buttonY, u * 0.3, buttonHeight,
    solid(highlight), buttonHeight / 2);
  const cta = textNode(child(), "CTA", d.cta, ink(highlight, base), BOLD,
    0.037 * u, w - 2 * pad - 0.09 * u, 0.078 * u, true);
  cta.textAlignHorizontal = "CENTER";
  button.resize(cta.width + 0.09 * u, buttonHeight);
  cta.x = pad + 0.045 * u;
  cta.y = buttonY + (buttonHeight - cta.height) / 2;

  const start = type ? 0.32 * u : (overlay ? 0.56 * h : 0.6 * h) + 0.025 * u;
  const end = buttonY - 0.03 * u;
  const title = textNode(child(), "Headline", d.headline, overlay ? WHITE : foreground,
    BOLD, (type ? 0.124 : 0.084) * u, w - 2 * pad, end - start);
  title.x = pad;
  title.y = type ? (start + end - title.height) / 2 : end - title.height;
}

function render(kit) {
  const page = figma.currentPage;
  const gap = 96;
  let x = figma.viewport.center.x - kit.drafts[0].width / 2;
  let y = figma.viewport.center.y - kit.drafts[0].height / 2;
  for (const node of page.children) {
    const bounds = node.absoluteRenderBounds || node.absoluteBoundingBox;
    if (bounds) x = Math.max(x, bounds.x + bounds.width + gap);
  }

  // Ask Figma to parse all media before adding any layers to the page.
  for (const d of kit.drafts) {
    d.logo = imageFill(d.logo, "FIT");
    d.images = d.images.map(image => imageFill(image, "FILL"));
  }

  // Every node is either one of these new roots or a child of a new frame.
  const roots = [];
  const frames = [];
  try {
    for (const d of kit.drafts) {
      const name = [d.revision, d.location, d.placement].join(" · ");
      let left = x;
      for (let i = 0; i < d.images.length; ++i) {
        const frame = figma.createFrame();
        roots.push(frame);
        frames.push(frame);
        frame.name = d.revision + "-" + (i + 1);
        frame.x = left;
        frame.y = y;
        draw(frame, kit, d, d.images[i], d.logo);
        left += d.width + gap;
      }
      // One separate text layer per draft. It stays out of exported artwork.
      const paper = figma.createRectangle();
      roots.push(paper);
      const primary = figma.createText();
      roots.push(primary);
      const em = Math.min(36, Math.max(16, Math.round(d.width / 36)));
      textNode(primary, name + " · Primary copy", d.primary, "#212624", REGULAR,
        em, d.width - 2 * em, Infinity);
      paper.name = name + " · Copy background";
      paper.resize(d.width, primary.height + 2 * em);
      paper.cornerRadius = em / 2;
      paper.fills = solid("#FAFAF8");
      paper.x = x;
      paper.y = y + d.height + gap / 2;
      primary.x = paper.x + em;
      primary.y = paper.y + em;
      y = paper.y + paper.height + gap * 2;
    }
    page.selection = frames;
    figma.viewport.scrollAndZoomIntoView(roots);
  } catch (error) {
    for (const node of roots) {
      if (!node.removed) node.remove();
    }
    throw error;
  }
}

figma.showUI(__html__, { width: 390, height: 496, themeColors: true });
let pending = null;
let busy = false;
figma.ui.onmessage = async message => {
  if (busy || !message) return;
  try {
    if (message.type === "inspect") {
      pending = null;
      const { kit, count } = validate(message.raw);
      pending = { kit, count, page: figma.currentPage, ticket: message.ticket };
      figma.ui.postMessage({
        type: "ready", ticket: message.ticket, brand: kit.brand, count, page: pending.page.name,
        drafts: kit.drafts.map(d => ({
          name: d.revision, layout: d.layout, size: d.width + " × " + d.height,
          count: d.images.length, photos: d.images.filter(Boolean).length,
          logo: Boolean(d.logo), headline: d.headline, cta: d.cta, primary: d.primary,
          host: d.host, location: d.location, placement: d.placement
        }))
      });
    } else if (message.type === "clear") {
      pending = null;
    } else if (message.type === "create" && pending && pending.ticket === message.ticket) {
      const { kit, count, page } = pending;
      pending = null;
      busy = true;
      await Promise.all([figma.loadFontAsync(REGULAR), figma.loadFontAsync(BOLD)]);
      check(figma.currentPage.id === page.id, "Page changed. Choose the handoff again.");
      render(kit);
      figma.closePlugin("Created " + count + " editable frame" + (count === 1 ? "" : "s") + ".");
    }
  } catch (error) {
    pending = null;
    figma.ui.postMessage({
      type: "error", ticket: message.ticket,
      message: error instanceof InputError ? error.message :
        "Could not import. Check access, the Inter fonts and your images, then choose the file again."
    });
  } finally {
    busy = false;
  }
};
