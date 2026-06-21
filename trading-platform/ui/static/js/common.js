// Common utilities shared across all pages

const REFRESH_MS = 3000;

function fmtPnl(val) {
  const n = parseFloat(val) || 0;
  return (n >= 0 ? "Rs." : "-Rs.") + Math.abs(n).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function pnlClass(val) {
  return parseFloat(val) >= 0 ? "pnl-pos" : "pnl-neg";
}

function fmtNum(val, decimals = 2) {
  return parseFloat(val || 0).toFixed(decimals);
}

function emptyRow(cols, msg = "No data") {
  return `<tr class="empty-row"><td colspan="${cols}">${msg}</td></tr>`;
}

function setElText(id, text) {
  const el = document.getElementById(id);
  if (el) el.textContent = text;
}

function setElHtml(id, html) {
  const el = document.getElementById(id);
  if (el) el.innerHTML = html;
}

function setElClass(id, cls) {
  const el = document.getElementById(id);
  if (el) { el.className = cls; }
}

function highlightNavLink() {
  const path = window.location.pathname;
  document.querySelectorAll(".nav-links a").forEach(a => {
    a.classList.toggle("active", a.getAttribute("href") === path);
  });
}

function updateClock() {
  const el = document.getElementById("nav-time");
  if (!el) return;
  const now = new Date();
  el.textContent = now.toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false });
}

function updateNavStatus(wsStatus) {
  const dot = document.getElementById("nav-ws-status");
  if (!dot) return;
  dot.className = "status-dot " + (wsStatus === "connected" ? "connected" : "disconnected");
}

async function pollStatus() {
  try {
    const r = await fetch("/api/status");
    const d = await r.json();
    updateNavStatus(d.ws_status);
  } catch (e) {}
}

document.addEventListener("DOMContentLoaded", () => {
  highlightNavLink();
  updateClock();
  setInterval(updateClock, 1000);
  pollStatus();
  setInterval(pollStatus, REFRESH_MS);
});
