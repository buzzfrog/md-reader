const files = document.getElementById("files");
const content = document.getElementById("content");
const status = document.getElementById("status");
const notice = document.getElementById("notice");
const themeNotice = document.getElementById("theme-notice");
const toc = document.getElementById("toc");
const search = document.getElementById("search");
const searchStatus = document.getElementById("search-status");
const theme = document.getElementById("theme");
const librarySelect = document.getElementById("library");
const headerDocument = document.getElementById("header-document");
const menu = document.getElementById("menu");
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
  [...content.querySelectorAll("h1, h2, h3, h4, h5, h6")]
    .find((heading) => heading.id === id)?.scrollIntoView();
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
menu.addEventListener("click", () => {
  const open = document.body.classList.toggle("sidebar-open");
  menu.setAttribute("aria-expanded", String(open));
});
document.addEventListener("click", (event) => {
  if (window.innerWidth > 700 || !document.body.classList.contains("sidebar-open")) return;
  if (!event.target.closest("#sidebar") && !event.target.closest("#menu")) {
    document.body.classList.remove("sidebar-open");
    menu.setAttribute("aria-expanded", "false");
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
