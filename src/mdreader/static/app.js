const files = document.getElementById("files");
const content = document.getElementById("content");
const status = document.getElementById("status");
const notice = document.getElementById("notice");
const themeNotice = document.getElementById("theme-notice");
const toc = document.getElementById("toc");
const search = document.getElementById("search");
const searchStatus = document.getElementById("search-status");
const searchResults = document.getElementById("search-results");
const theme = document.getElementById("theme");
const librarySelect = document.getElementById("library");
let libraries = [];
let currentRoot = "0";
let initial;
let currentPath;
let currentHtml;
let navigation = 0;
let searchRequest = 0;
let activeQuery = "";
let refreshRunning = false;
let fileSignature;
let resultSignature;

function documentUrl(path) {
  const params = new URLSearchParams({file: path});
  if (currentRoot !== "0") params.set("root", currentRoot);
  return `/?${params}`;
}

function renderFiles(paths) {
  const signature = JSON.stringify([currentRoot, paths]);
  if (signature === fileSignature) return;
  fileSignature = signature;
  files.replaceChildren();
  for (const path of paths) {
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
    resultSignature = undefined;
    ++searchRequest;
    searchResults.replaceChildren();
    searchStatus.textContent = "";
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

async function runSearch(query) {
  const request = ++searchRequest;
  const root = currentRoot;
  if (!query) {
    searchResults.replaceChildren();
    resultSignature = undefined;
    searchStatus.textContent = "";
    return;
  }
  try {
    const response = await fetch(`/api/search?${new URLSearchParams({q: query, root})}`);
    if (!response.ok) throw new Error(`Search failed (${response.status}).`);
    const data = await response.json();
    if (request !== searchRequest || root !== currentRoot) return;
    const signature = JSON.stringify(data.results);
    if (signature !== resultSignature) {
      resultSignature = signature;
      searchResults.replaceChildren();
      for (const result of data.results) {
        const link = document.createElement("a");
        link.href = documentUrl(result.path);
        link.textContent = `${result.path}:${result.line}`;
        const excerpt = document.createElement("small");
        excerpt.textContent = result.text;
        link.append(excerpt);
        searchResults.append(link);
      }
    }
    searchStatus.textContent = `${data.results.length} matching lines.`;
    if (data.errors.length) {
      searchStatus.textContent += ` Could not read: ${data.errors.join(", ")}.`;
    }
  } catch (error) {
    if (request === searchRequest) searchStatus.textContent = error.message;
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
    if (activeQuery) await runSearch(activeQuery);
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
librarySelect.addEventListener("change", () => {
  const params = new URLSearchParams();
  if (librarySelect.value !== "0") params.set("root", librarySelect.value);
  history.pushState(null, "", params.size ? `/?${params}` : "/");
  loadDocument();
});
document.getElementById("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  activeQuery = search.value.trim();
  runSearch(activeQuery);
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
