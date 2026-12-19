mermaid.initialize({
  startOnLoad: false,
  securityLevel: "strict",
  htmlLabels: false,
  suppressErrorRendering: true,
});
document.addEventListener("click", (event) => event.preventDefault());
window.addEventListener("message", async (event) => {
  if (event.source !== parent || event.data?.type !== "mdreader-diagram") return;
  const diagram = document.getElementById("diagram");
  const error = document.getElementById("error");
  try {
    const result = await mermaid.render("diagram-svg", event.data.source);
    diagram.innerHTML = result.svg;
    error.textContent = "";
  } catch (reason) {
    diagram.replaceChildren();
    error.textContent = `Unable to render Mermaid diagram: ${reason.message || reason}\n\n${event.data.source}`;
  }
  parent.postMessage({type: "mdreader-diagram-height", height: document.documentElement.scrollHeight}, "*");
});
