// Positions page

async function fetchPositions() {
  try {
    const r = await fetch("/api/positions");
    const rows = await r.json();
    const tbody = document.querySelector("#positions-table tbody");
    setElText("pos-count", rows.length);
    if (!rows.length) { tbody.innerHTML = emptyRow(12); return; }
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
        <td>${p.trailing_stop ? fmtNum(p.trailing_stop) : "--"}</td>
        <td class="${pnlClass(unreal)}">${fmtPnl(unreal)}</td>
        <td>${p.entry_time || "--"}</td>
        <td>${p.strategy || "--"}</td>
        <td>${p.score || 0}</td>
      </tr>`;
    }).join("");
  } catch (e) {}
}

document.addEventListener("DOMContentLoaded", () => {
  fetchPositions();
  setInterval(fetchPositions, 3000);
});
