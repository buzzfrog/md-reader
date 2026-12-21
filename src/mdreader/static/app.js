const files = document.getElementById("files");
const content = document.getElementById("content");
const status = document.getElementById("status");
const notice = document.getElementById("notice");
const themeNotice = document.getElementById("theme-notice");
const paneNotice = document.getElementById("pane-notice");
const toc = document.getElementById("toc");
const search = document.getElementById("search");
const searchStatus = document.getElementById("search-status");
const theme = document.getElementById("theme");
const librarySelect = document.getElementById("library");
const headerDocument = document.getElementById("header-document");
const menu = document.getElementById("menu");
const outlineToggle = document.getElementById("outline-toggle");
const narrowScreen = window.matchMedia("(max-width: 700px)");
const panes = {
  files: {element: document.getElementById("sidebar"), button: menu, label: "files"},
  outline: {element: document.getElementById("outline"), button: outlineToggle, label: "outline"},
};
const paneStates = {
  desktop: {files: true, outline: false},
  narrow: {files: false, outline: false},
};
let paneLayout = narrowScreen.matches ? "narrow" : "desktop";
const textSmaller = document.getElementById("text-smaller");
const textLarger = document.getElementById("text-larger");
const readingWidth = document.getElementById("reading-width");
const collapseAll = document.getElementById("collapse-all");
const expandAll = document.getElementById("expand-all");
let libraries = [];
let currentRoot = "0";
let initial;
let currentPath;
let currentHtml;
let navigation = 0;
let activeQuery = "";
let currentFiles = [];
let refreshRunning = false;
let fileSignature;
let readerFontSize = 15;
const collapsedHeadings = new Set();

function readPaneState(layout) {
  try {
    const saved = localStorage.getItem(`mdreader-panes-${layout}`);
    if (saved === null) return;
    const state = JSON.parse(saved);
    if (!state || typeof state.files !== "boolean" || typeof state.outline !== "boolean" ||
        (layout === "narrow" && state.files && state.outline)) {
      throw new Error("Invalid saved pane visibility.");
    }
    paneStates[layout] = state;
  } catch (error) {
    paneNotice.textContent = `Pane preferences unavailable: ${error.message}`;
  }
}

function renderPanes() {
  const state = paneStates[paneLayout];
  for (const [name, pane] of Object.entries(panes)) {
    const open = state[name];
    if (!open && pane.element.contains(document.activeElement)) pane.button.focus();
    pane.element.hidden = !open;
    document.body.classList.toggle(`${name}-open`, open);
    pane.button.setAttribute("aria-expanded", String(open));
    const label = `${open ? "Hide" : "Show"} ${pane.label} pane`;
    pane.button.setAttribute("aria-label", label);
    pane.button.title = label;
  }
}

function setPane(name, open) {
  const state = paneStates[paneLayout];
  state[name] = open;
  if (paneLayout === "narrow" && open) {
    state[name === "files" ? "outline" : "files"] = false;
  }
  renderPanes();
  try {
    localStorage.setItem(`mdreader-panes-${paneLayout}`, JSON.stringify(state));
  } catch (error) {
    paneNotice.textContent = `Pane preferences could not be saved: ${error.message}`;
  }
}

readPaneState("desktop");
readPaneState("narrow");
renderPanes();
narrowScreen.addEventListener("change", () => {
  paneLayout = narrowScreen.matches ? "narrow" : "desktop";
  renderPanes();
});
for (const [name, pane] of Object.entries(panes)) {
  pane.button.addEventListener("click", (event) => {
    const open = !paneStates[paneLayout][name];
    setPane(name, open);
    if (name === "outline" && open && event.detail === 0) {
      pane.element.querySelector("a[href]")?.focus();
    }
  });
}

function setReaderFontSize(size) {
  readerFontSize = Math.min(22, Math.max(14, size));
  content.style.fontSize = `${readerFontSize}px`;
  textSmaller.disabled = readerFontSize === 14;
  textLarger.disabled = readerFontSize === 22;
}
setReaderFontSize(readerFontSize);

function documentUrl(path) {
  const params = new URLSearchParams({file: path});
  if (currentRoot !== "0") params.set("root", currentRoot);
  return `/?${params}`;
}

function renderFiles(paths) {
  currentFiles = paths;
  const signature = JSON.stringify([currentRoot, paths, activeQuery]);
  if (signature === fileSignature) return;
  fileSignature = signature;
  files.replaceChildren();
  const matches = paths.filter((path) =>
    path.slice(path.lastIndexOf("/") + 1).toLowerCase().includes(activeQuery)
  );
  searchStatus.textContent = activeQuery ? `${matches.length} matching files.` : "";
  for (const path of matches) {
    const link = document.createElement("a");
    link.href = documentUrl(path);
    link.dataset.path = path;
    link.textContent = path;
    link.classList.toggle("active", path === currentPath);
    files.append(link);
  }
}

function renderToc() {
  toc.replaceChildren();
  for (const heading of content.querySelectorAll("h1, h2, h3, h4, h5, h6")) {
    const link = document.createElement("a");
    link.href = `#${encodeURIComponent(heading.id)}`;
    link.textContent = heading.textContent;
    link.className = `level-${heading.tagName.slice(1)}`;
    toc.append(link);
  }
}

function updateSection(section, collapsed) {
  const heading = section.firstElementChild;
  const button = heading.querySelector(".section-toggle");
  const sectionContent = section.querySelector(":scope > .reader-section-content");
  const headingId = button.dataset.headingId;
  sectionContent.hidden = collapsed;
  button.setAttribute("aria-expanded", String(!collapsed));
  button.setAttribute("aria-label", `${collapsed ? "Expand" : "Collapse"} section: ${button.dataset.headingTitle}`);
  if (collapsed) collapsedHeadings.add(headingId);
  else collapsedHeadings.delete(headingId);
}

function makeSectionsCollapsible() {
  const nodes = [...content.childNodes];
  const root = document.createDocumentFragment();
  const stack = [];
  let sectionIndex = 0;
  const reservedIds = new Set(
    [...content.querySelectorAll("[id]")].map((element) => element.id)
  );
  const nextSectionId = () => {
    let id;
    do {
      id = `mdreader-section-${sectionIndex++}`;
    } while (reservedIds.has(id));
    reservedIds.add(id);
    return id;
  };

  content.replaceChildren();
  for (const node of nodes) {
    const isHeading = node.nodeType === Node.ELEMENT_NODE && /^H[1-6]$/.test(node.tagName);
    const level = isHeading ? Number(node.tagName.slice(1)) : 0;
    while (stack.length && level && stack.at(-1).level >= level) stack.pop();
    const parent = stack.at(-1)?.content || root;

    if (!isHeading) {
      parent.append(node);
      continue;
    }

    const heading = node;
    const section = document.createElement("section");
    section.className = "reader-section";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "section-toggle";
    button.dataset.headingId = heading.id;
    button.dataset.headingTitle = heading.textContent;
    button.setAttribute("aria-expanded", "true");
    button.setAttribute("aria-label", `Collapse section: ${heading.textContent}`);
    button.setAttribute("aria-controls", nextSectionId());
    button.innerHTML = '<span aria-hidden="true"></span>';
    heading.append(button);

    const sectionContent = document.createElement("div");
    sectionContent.className = "reader-section-content";
    sectionContent.id = button.getAttribute("aria-controls");
    section.append(heading, sectionContent);
    parent.append(section);
    stack.push({level, content: sectionContent});

    if (collapsedHeadings.has(heading.id)) updateSection(section, true);
  }
  content.append(root);
  const hasSections = content.querySelector(".section-toggle") !== null;
  collapseAll.disabled = !hasSections;
  expandAll.disabled = !hasSections;
}

function renderDiagrams() {
  for (const code of content.querySelectorAll("pre > code.language-mermaid")) {
    const frame = document.createElement("iframe");
    frame.className = "mermaid-frame";
    frame.title = "Mermaid diagram";
    frame.setAttribute("sandbox", "allow-scripts");
    frame.src = "/static/diagram.html";
    const source = code.textContent;
    frame.addEventListener("load", () => {
      frame.contentWindow.postMessage({type: "mdreader-diagram", source}, "*");
    });
    code.parentElement.replaceWith(frame);
  }
}

window.addEventListener("message", (event) => {
  if (event.data?.type !== "mdreader-diagram-height" || !Number.isFinite(event.data.height)) return;
  const frame = [...content.querySelectorAll("iframe.mermaid-frame")]
    .find((item) => item.contentWindow === event.source);
  if (frame) frame.height = String(Math.max(120, Math.min(event.data.height + 16, 5000)));
});

function scrollToHeading() {
  const id = decodeURIComponent(location.hash.slice(1));
  const heading = [...content.querySelectorAll("h1, h2, h3, h4, h5, h6")]
    .find((item) => item.id === id);
  if (!heading) return;

  let section = heading.closest(".reader-section");
  while (section) {
    updateSection(section, false);
    section = section.parentElement.closest(".reader-section");
  }
  heading.scrollIntoView();
}

async function loadDocument({poll = false} = {}) {
  const params = new URLSearchParams(location.search);
  const selectedRoot = params.get("root") || "0";
  const selectedLibrary = libraries.find((library) => library.id === selectedRoot);
  if (!selectedLibrary) {
    status.textContent = "Unknown repository.";
    return;
  }
  const rootChanged = selectedRoot !== currentRoot;
  currentRoot = selectedRoot;
  librarySelect.value = currentRoot;
  initial = selectedLibrary.initial;
  const path = params.get("file") || initial;
  const request = poll ? navigation : ++navigation;
  if (rootChanged) {
    fileSignature = undefined;
    renderFiles([]);
    refresh();
  }
  if (!poll) {
    currentPath = path;
    currentHtml = undefined;
    collapsedHeadings.clear();
    status.textContent = "Loading...";
    content.replaceChildren();
    toc.replaceChildren();
  }
  try {
    const response = await fetch(`/api/document?${new URLSearchParams({path, root: selectedRoot})}`);
    if (!response.ok) throw new Error(`Unable to load document (${response.status}).`);
    const data = await response.json();
    if (request !== navigation || path !== currentPath || selectedRoot !== currentRoot) return;
    const changed = data.html !== currentHtml;
    if (changed) {
      content.innerHTML = data.html;
      currentHtml = data.html;
      makeSectionsCollapsible();
      renderToc();
      renderDiagrams();
    }
    status.textContent = "";
    document.title = `${path} - Markdown Reader`;
    headerDocument.textContent = path;
    for (const link of files.querySelectorAll("a")) {
      link.classList.toggle("active", link.dataset.path === path);
    }
    if (!poll) {
      if (location.hash) scrollToHeading();
      else window.scrollTo(0, 0);
    }
  } catch (error) {
    if (request !== navigation || path !== currentPath || selectedRoot !== currentRoot) return;
    status.textContent = error.message;
  }
}

async function refresh() {
  if (refreshRunning || document.hidden) return;
  refreshRunning = true;
  const root = currentRoot;
  try {
    const response = await fetch(`/api/files?${new URLSearchParams({root})}`);
    if (!response.ok) throw new Error(`Unable to refresh files (${response.status}).`);
    const data = await response.json();
    if (root !== currentRoot) return;
    renderFiles(data.files);
    await loadDocument({poll: true});
    notice.textContent = "";
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    refreshRunning = false;
    if (root !== currentRoot) refresh();
  }
}

async function start() {
  try {
    const response = await fetch("/api/libraries");
    if (!response.ok) throw new Error(`Unable to load repositories (${response.status}).`);
    libraries = await response.json();
    for (const library of libraries) {
      const option = document.createElement("option");
      option.value = library.id;
      option.textContent = `${library.name} (${Number(library.id) + 1})`;
      librarySelect.append(option);
    }
    librarySelect.hidden = libraries.length < 2;
    document.getElementById("library-label").hidden = libraries.length < 2;
    await loadDocument();
    await refresh();
    setInterval(refresh, 2000);
  } catch (error) {
    status.textContent = error.message;
  }
}

function setTheme(dark) {
  document.body.classList.toggle("dark", dark);
  theme.setAttribute("aria-pressed", String(dark));
  const label = theme.querySelector(".theme-label");
  if (label) label.textContent = dark ? "Light" : "Dark";
}

try {
  setTheme(localStorage.getItem("mdreader-theme") === "dark");
} catch (error) {
  themeNotice.textContent = `Theme preference unavailable: ${error.message}`;
}
theme.addEventListener("click", () => {
  const dark = !document.body.classList.contains("dark");
  setTheme(dark);
  try {
    localStorage.setItem("mdreader-theme", dark ? "dark" : "light");
  } catch (error) {
    themeNotice.textContent = `Theme preference could not be saved: ${error.message}`;
  }
});
textSmaller.addEventListener("click", () => {
  setReaderFontSize(readerFontSize - 1);
});
textLarger.addEventListener("click", () => {
  setReaderFontSize(readerFontSize + 1);
});
readingWidth.addEventListener("click", () => {
  const wide = document.body.classList.toggle("wide-reading");
  readingWidth.setAttribute("aria-pressed", String(wide));
  readingWidth.textContent = wide ? "Narrower" : "Wider";
});
collapseAll.addEventListener("click", () => {
  for (const section of content.querySelectorAll(".reader-section")) updateSection(section, true);
});
expandAll.addEventListener("click", () => {
  for (const section of content.querySelectorAll(".reader-section")) updateSection(section, false);
});
content.addEventListener("click", (event) => {
  const button = event.target.closest(".section-toggle");
  if (!button) return;
  const section = button.closest(".reader-section");
  updateSection(section, button.getAttribute("aria-expanded") === "true");
});
document.addEventListener("click", (event) => {
  if (paneLayout !== "narrow") return;
  if (event.target.closest("#sidebar, #outline, #menu, #outline-toggle")) return;
  for (const name of Object.keys(panes)) {
    if (paneStates.narrow[name]) setPane(name, false);
  }
});
librarySelect.addEventListener("change", () => {
  const params = new URLSearchParams();
  if (librarySelect.value !== "0") params.set("root", librarySelect.value);
  history.pushState(null, "", params.size ? `/?${params}` : "/");
  loadDocument();
});
document.getElementById("search-form").addEventListener("submit", (event) => event.preventDefault());
search.addEventListener("input", () => {
  activeQuery = search.value.trim().toLowerCase();
  renderFiles(currentFiles);
});
document.addEventListener("click", (event) => {
  const link = event.target.closest("a");
  if (!link || link.origin !== location.origin || link.pathname !== "/" ||
      event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  if (link.search === location.search && link.hash) {
    event.preventDefault();
    history.pushState(null, "", link.href);
    scrollToHeading();
    return;
  }
  if (!link.search) return;
  event.preventDefault();
  history.pushState(null, "", link.href);
  loadDocument();
});
window.addEventListener("popstate", loadDocument);
start();
