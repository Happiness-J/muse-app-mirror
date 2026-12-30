const fs = require("fs");
const vm = require("vm");
const pageSource = fs.readFileSync(process.env.M223_PAGE, "utf8");
const cssSource = process.env.M339_CSS ? fs.readFileSync(process.env.M339_CSS, "utf8") : "";
function cssMinHeight(selector) {
  const escaped = selector.replace(/[.]/g, "\\.");
  const pattern = new RegExp(escaped + "(?:\\s*,\\s*\\.[\\w-]+)?\\s*\\{[^}]*min-height:\\s*([^;]+);", "g");
  const found = Array.from(cssSource.matchAll(pattern));
  if (!found.length) return "";
  const narrow = process.env.M339_LANG === "en";
  return (narrow ? found[found.length - 1][1] : found[0][1]).trim();
}
const versionMinHeight = cssMinHeight(".version-line");
const fileMetaMinHeight = cssMinHeight(".file-meta");
const responses = JSON.parse(fs.readFileSync(process.env.M223_RESPONSES, "utf8"));
let cursor = 0;

function element(id) {
  return {
    id: id,
    _text: "",
    className: "",
    _href: "",
    firstChild: null,
    set href(value) { this._href = String(value); },
    get href() { return this._href; },
    dataset: {},
    children: [],
    attributes: {},
    listeners: {},
    set textContent(value) { this._text = String(value); this.children = []; this.firstChild = null; },
    get textContent() {
      if (this.children.length) return this.children.map((child) => child.textContent || "").join("");
      return this._text;
    },
    appendChild(child) { this.children.push(child); this.firstChild = this.children[0]; this._text = ""; return child; },
    removeChild(child) { this.children = this.children.filter((item) => item !== child); this.firstChild = this.children[0] || null; return child; },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null; },
    removeAttribute(name) { delete this.attributes[name]; },
    addEventListener(type, handler) { this.listeners[type] = handler; },
    click() { if (this.listeners.click) this.listeners.click(); }
  };
}

const elements = {};
function make(id) {
  const node = element(id);
  node.classList = {
    names: new Set(),
    add(...values) { values.forEach((value) => this.names.add(value)); node.className = Array.from(this.names).join(" "); },
    remove(...values) { values.forEach((value) => this.names.delete(value)); node.className = Array.from(this.names).join(" "); },
    contains(value) { return this.names.has(value); }
  };
  elements[id] = node;
  return node;
}
["status", "release-meta", "main-download", "main-download-label", "main-download-meta", "dependencies", "verification-links", "release-page-link", "hash-value", "verify-command", "copy-hash", "lang-zh", "lang-en", "copy-command", "install-command", "checksum-link", "manual-release"].forEach(make);
elements["release-meta"].style = {};
elements["main-download-meta"].style = {};
const button = elements["main-download"];
button.classList.add("is-pending");
button.setAttribute("href", "https://github.com/fixture/mirror/releases/latest");
button.setAttribute("aria-disabled", "true");

const structured = element("ld");
structured.setAttribute("type", "application/ld+json");
structured.textContent = JSON.stringify({
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  softwareVersion: "6.36.100.0",
  downloadUrl: "https://github.com/fixture/mirror/releases/latest"
});

const document = {
  getElementById(id) { return elements[id] || null; },
  createElement() { return element(""); },
  createDocumentFragment() { return element("fragment"); },
  createTextNode(text) { return { textContent: String(text) }; },
  documentElement: { lang: "zh-CN", getAttribute() { return null; }, hasAttribute() { return false; }, setAttribute() {} },
  querySelector() { return { setAttribute() {}, getAttribute() { return ""; } }; },
  querySelectorAll(selector) {
    return selector === 'script[type="application/ld+json"]' ? [structured] : [];
  },
  title: ""
};

function responseFor(item) {
  return {
    ok: item.status >= 200 && item.status < 300,
    status: item.status,
    json() {
      if (item.raw) return Promise.reject(new Error("raw body is not parsed"));
      if (typeof item.body === "string") return Promise.reject(new SyntaxError("Unexpected token"));
      return Promise.resolve(item.body);
    },
    text() {
      if (typeof item.body === "string") return Promise.resolve(item.body);
      return Promise.resolve(JSON.stringify(item.body));
    }
  };
}

const windowObject = {
  MUSE_MIRROR_CONFIG: { repo: "fixture/mirror" },
  location: { hostname: "example.test", pathname: "/", search: "", hash: "" },
  history: { replaceState(state, title, url) { windowObject.location.search = String(url).split("#")[0]; } },
  localStorage: { getItem() { return ""; }, setItem() {} },
  matchMedia(query) { return { matches: query === "(max-width: 720px)", media: query, addEventListener() {}, addListener() {} }; },
  setTimeout() { return 0; },
  addEventListener() {}
};
windowObject.window = windowObject;

function snapshot() {
  let version = null;
  let present = false;
  let fileSize = null;
  let sizePresent = false;
  try {
    const data = JSON.parse(structured.textContent || "");
    present = Object.prototype.hasOwnProperty.call(data, "softwareVersion");
    version = present ? data.softwareVersion : null;
    sizePresent = Object.prototype.hasOwnProperty.call(data, "fileSize");
    fileSize = sizePresent ? data.fileSize : null;
  } catch (error) {
    version = "unreadable";
    fileSize = "unreadable";
  }
  let downloadUrl = null;
  try {
    const parsed = JSON.parse(structured.textContent || "");
    downloadUrl = Object.prototype.hasOwnProperty.call(parsed, "downloadUrl") ? parsed.downloadUrl : null;
  } catch (error) {
    downloadUrl = "unreadable";
  }
  return {
    softwareVersion: version,
    versionPresent: present,
    fileSize: fileSize,
    downloadUrl: downloadUrl,
    href: button.href || button.getAttribute("href"),
    label: elements["main-download-label"].textContent,
    meta: elements["release-meta"].textContent,
    status: elements.status.textContent,
    links: elements["verification-links"].children.map((child) => ({ text: child.textContent, href: child.href || "" })),
    deps: elements.dependencies.children.map((child) => ({ text: child.textContent, href: child.href || "" })),
    buttonClass: button.className,
    buttonDisabled: button.getAttribute("aria-disabled"),
    hash: elements["hash-value"] ? elements["hash-value"].textContent : "",
    verify: elements["verify-command"] ? elements["verify-command"].textContent : "",
    fileMeta: elements["main-download-meta"] ? elements["main-download-meta"].textContent : "",
    versionMinHeight: versionMinHeight,
    fileMetaMinHeight: fileMetaMinHeight,
    releaseHref: elements["release-page-link"] ? (elements["release-page-link"].href || elements["release-page-link"].getAttribute("href") || "") : "",
    checksumHref: elements["checksum-link"] ? (elements["checksum-link"].href || elements["checksum-link"].getAttribute("href") || "") : "",
    manualHref: elements["manual-release"] ? (elements["manual-release"].href || elements["manual-release"].getAttribute("href") || "") : ""
  };
}

if (process.env.M339_LANG === "en") {
  windowObject.location.search = "?lang=en";
  windowObject.innerWidth = 390;
}
const context = vm.createContext({
  window: windowObject,
  document: document,
  console: console,
  fetch() {
    const item = responses[cursor++] || { status: 503, body: {} };
    if (item.status === 0) return Promise.reject(new Error(item.message || "offline"));
    return Promise.resolve(responseFor(item));
  }
});

vm.runInContext(pageSource, context, { filename: "app.js" });

function settle() {
  return new Promise((resolve) => setImmediate(() => setImmediate(resolve)));
}

(async () => {
  const seen = [];
  const steps = Math.max(1, responses.length);
  for (let step = 0; step < steps; step += 1) {
    if (step > 0) vm.runInContext("window.__reloadDownload();", context, { filename: "reload.js" });
    await settle();
    const current = snapshot();
    if (step === 0 && process.env.M339_LANG === "en") {
      const waiting = snapshot();
      waiting.meta = vm.runInContext("window.__waitingMeta || \"\"", context);
      waiting.fileMeta = vm.runInContext("window.__waitingFile || \"\"", context);
      seen.push(waiting);
    }
    seen.push(current);
    if (process.env.M342_SWITCH && step === 1) {
      vm.runInContext("window.__switchDownloadLanguage(" + JSON.stringify(process.env.M342_SWITCH) + ");", context, { filename: "switch.js" });
      seen.push(snapshot());
    }
  }
  process.stdout.write(JSON.stringify(seen));
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
