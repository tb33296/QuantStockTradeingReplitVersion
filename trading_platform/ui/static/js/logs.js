// Logs page

let lastLineCount = 0;

function levelClass(line) {
  if (line.includes("| ERROR")) return "ERROR";
  if (line.includes("| WARNING")) return "WARNING";
  if (line.includes("| INFO")) return "INFO";
  if (line.includes("| DEBUG")) return "DEBUG";
  return "";
}

async function fetchLogs() {
  try {
    const r = await fetch("/api/logs");
    const d = await r.json();
    const lines = d.lines || [];
    if (lines.length === lastLineCount) return;
    lastLineCount = lines.length;

    const container = document.getElementById("log-container");
    container.innerHTML = lines.map(l => {
      const cls = levelClass(l);
      return `<div class="log-line ${cls}">${escapeHtml(l)}</div>`;
    }).join("");

    const autoScroll = document.getElementById("auto-scroll");
    if (autoScroll && autoScroll.checked) {
      container.scrollTop = container.scrollHeight;
    }
  } catch (e) {}
}

function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function clearDisplay() {
  document.getElementById("log-container").innerHTML = "";
  lastLineCount = 0;
}

document.addEventListener("DOMContentLoaded", () => {
  fetchLogs();
  setInterval(fetchLogs, 3000);
});
