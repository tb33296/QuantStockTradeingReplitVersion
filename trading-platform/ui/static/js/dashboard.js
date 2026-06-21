// Dashboard page polling

const REFRESH = 3000;

function colorPnl(el, val) {
  el.textContent = fmtPnl(val);
  el.className = "card-value pnl " + pnlClass(val);
}

async function fetchStatus() {
  try {
    const r = await fetch("/api/status");
    const d = await r.json();
    setElText("ws-status", d.ws_status || "--");
    setElText("memory-usage", (d.memory_mb || 0) + " MB");
    setElText("cpu-usage", (d.cpu_pct || 0) + "%");
    setElText("watchlist-size", (d.watchlist_size || 0) + " stocks");
    setElText("open-positions", d.open_positions || 0);
    setElText("regime-badge", (d.regime || "--").toUpperCase());
    setElText("regime-detail", d.regime || "--");
    setElText("entry-allowed", d.is_entry_allowed ? "YES" : "NO");
    setElText("trading-halted", d.trading_halted ? "YES" : "NO");
    setElText("in-cooldown", d.in_cooldown ? "YES" : "NO");
    setElText("consecutive-losses", d.consecutive_losses || 0);
    colorPnl(document.getElementById("realized-pnl"), d.realized_pnl);
    colorPnl(document.getElementById("unrealized-pnl"), d.unrealized_pnl);
    colorPnl(document.getElementById("gross-pnl"), (d.realized_pnl || 0) + (d.unrealized_pnl || 0));
  } catch (e) {}
}

async function fetchPositions() {
  try {
    const r = await fetch("/api/positions");
    const rows = await r.json();
    const tbody = document.querySelector("#positions-mini tbody");
    if (!rows.length) { tbody.innerHTML = emptyRow(9); return; }
    tbody.innerHTML = rows.map(p => {
      const unreal = parseFloat(p.unrealized_pnl) || 0;
      return `<tr>
        <td>${p.symbol}</td>
        <td>${p.direction}</td>
        <td>${p.quantity}</td>
        <td>${fmtNum(p.entry_price)}</td>
        <td>${fmtNum(p.current_price)}</td>
        <td>${fmtNum(p.stop_loss)}</td>
        <td>${fmtNum(p.target)}</td>
        <td class="${pnlClass(unreal)}">${fmtPnl(unreal)}</td>
        <td>${p.strategy || "--"}</td>
      </tr>`;
    }).join("");
  } catch (e) {}
}

async function fetchSectors() {
  try {
    const r = await fetch("/api/sector_strength");
    const d = await r.json();
    const tbody = document.querySelector("#sector-table tbody");
    const rows = Object.entries(d);
    if (!rows.length) { tbody.innerHTML = emptyRow(2, "No sector data"); return; }
    rows.sort((a, b) => b[1] - a[1]);
    tbody.innerHTML = rows.map(([sector, val]) => {
      const cls = val >= 0 ? "pnl-pos" : "pnl-neg";
      return `<tr><td>${sector}</td><td class="${cls}">${fmtNum(val, 3)}%</td></tr>`;
    }).join("");
  } catch (e) {}
}

function refresh() {
  fetchStatus();
  fetchPositions();
  fetchSectors();
}

document.addEventListener("DOMContentLoaded", () => {
  refresh();
  setInterval(refresh, REFRESH);
});
